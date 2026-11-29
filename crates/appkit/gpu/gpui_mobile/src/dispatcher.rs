//! Where gpui's work runs on a phone: background work on a pool of
//! threads, work for later on a timer thread, and the main thread's
//! work in a queue the system's loop drains when it is woken. The
//! dispatcher knows nothing of the system but how to wake it: the host
//! gives it that.

use std::cmp::Reverse;
use std::collections::BinaryHeap;
use std::sync::{Arc, Mutex, mpsc};
use std::thread::{self, ThreadId};
use std::time::{Duration, Instant};

use gpui::{PlatformDispatcher, Priority, PriorityQueueReceiver, PriorityQueueSender, RunnableVariant, profiler};

/// How the main thread is asked to look at its queue: a call any thread
/// may make.
pub type Wake = Arc<dyn Fn() + Send + Sync>;

/// The fewest background threads, on a phone that says it has fewer cores.
const FEWEST: usize = 2;

/// Work that waits until a moment.
struct Later {
    at: Instant,
    order: u64,
    runnable: RunnableVariant,
}

impl PartialEq for Later {
    fn eq(&self, other: &Self) -> bool {
        (self.at, self.order) == (other.at, other.order)
    }
}

impl Eq for Later {}

impl PartialOrd for Later {
    fn partial_cmp(&self, other: &Self) -> Option<std::cmp::Ordering> {
        Some(self.cmp(other))
    }
}

impl Ord for Later {
    fn cmp(&self, other: &Self) -> std::cmp::Ordering {
        (self.at, self.order).cmp(&(other.at, other.order))
    }
}

pub struct MobileDispatcher {
    main: PriorityQueueSender<RunnableVariant>,
    /// The main thread's queue, drained by it alone.
    queue: Mutex<PriorityQueueReceiver<RunnableVariant>>,
    background: PriorityQueueSender<RunnableVariant>,
    later: Mutex<mpsc::Sender<(Duration, RunnableVariant)>>,
    wake: Wake,
    main_thread: ThreadId,
}

/// Run one piece of work, timed as gpui's other dispatchers time it.
fn run(runnable: RunnableVariant) {
    let (spawned, location) = (runnable.metadata().spawned, runnable.metadata().location);
    profiler::update_running_task(spawned, location);
    runnable.run();
    profiler::save_task_timing();
}

impl MobileDispatcher {
    /// A dispatcher whose main thread is the one this is made on.
    pub fn new(wake: Wake) -> Self {
        let (background, pool) = PriorityQueueReceiver::new();
        let count = thread::available_parallelism().map_or(FEWEST, |count| count.get().max(FEWEST));
        (0..count).for_each(|index| {
            let pool: PriorityQueueReceiver<RunnableVariant> = pool.clone();
            let spawned = thread::Builder::new().name(format!("Worker-{index}")).spawn(move || pool.iter().for_each(run));
            spawned.err().into_iter().for_each(|error| log::error!("a worker thread could not start: {error}"));
        });
        let (later, waiting) = mpsc::channel();
        let timer = thread::Builder::new().name("Timer".into()).spawn(move || timer(waiting));
        timer.err().into_iter().for_each(|error| log::error!("the timer thread could not start: {error}"));
        let (main, queue) = PriorityQueueReceiver::new();
        Self { main, queue: Mutex::new(queue), background, later: Mutex::new(later), wake, main_thread: thread::current().id() }
    }

    /// Run what waits for the main thread, on the main thread: what the
    /// system's loop does when it is woken. `true` when anything ran.
    pub fn drain(&self) -> bool {
        let mut ran = false;
        loop {
            // The lock is let go before the work runs: work may queue more.
            let next = self.queue.lock().ok().and_then(|mut queue| queue.try_pop().ok().flatten());
            match next {
                Some(runnable) => {
                    run(runnable);
                    ran = true;
                }
                None => return ran,
            }
        }
    }
}

/// The timer thread: each piece of work waits in order of its moment,
/// and is handed to the main thread's queue once that moment comes.
fn timer(waiting: mpsc::Receiver<(Duration, RunnableVariant)>) {
    let mut heap: BinaryHeap<Reverse<Later>> = BinaryHeap::new();
    let mut order = 0;
    loop {
        let now = Instant::now();
        while heap.peek().is_some_and(|Reverse(next)| next.at <= now) {
            heap.pop().into_iter().for_each(|Reverse(due)| run(due.runnable));
        }
        let wait = heap.peek().map(|Reverse(next)| next.at.saturating_duration_since(now));
        let got = match wait {
            Some(wait) => waiting.recv_timeout(wait).map_err(|error| matches!(error, mpsc::RecvTimeoutError::Disconnected)),
            None => waiting.recv().map_err(|_| true),
        };
        match got {
            Ok((after, runnable)) => {
                order += 1;
                heap.push(Reverse(Later { at: Instant::now() + after, order, runnable }));
            }
            // Gone quiet: the time of the first came.
            Err(false) => {}
            // The dispatcher is gone: what waited is left, not dropped, as
            // gpui's other dispatchers leave it.
            Err(true) => return std::mem::forget(heap),
        }
    }
}

impl PlatformDispatcher for MobileDispatcher {
    fn is_main_thread(&self) -> bool {
        thread::current().id() == self.main_thread
    }

    fn dispatch(&self, runnable: RunnableVariant, priority: Priority) {
        // A send fails only when the workers are gone, as the app ends.
        _ = self.background.send(priority, runnable).map_err(std::mem::forget);
    }

    fn dispatch_on_main_thread(&self, runnable: RunnableVariant, priority: Priority) {
        // Work that may not leave the main thread is forgotten, not
        // dropped here, when the queue is gone.
        match self.main.send(priority, runnable) {
            Ok(()) => (self.wake)(),
            Err(error) => std::mem::forget(error),
        }
    }

    fn dispatch_after(&self, duration: Duration, runnable: RunnableVariant) {
        // Runs on the timer thread when due: gpui's timers only wake the
        // task that waits, which then runs wherever it belongs.
        let sent = self.later.lock().map(|later| later.send((duration, runnable)));
        if let Ok(Err(error)) = sent {
            std::mem::forget(error);
        }
    }

    fn spawn_realtime(&self, f: Box<dyn FnOnce() + Send>) {
        let spawned = thread::Builder::new().name("Realtime".into()).spawn(f);
        spawned.err().into_iter().for_each(|error| log::error!("a realtime thread could not start: {error}"));
    }
}
