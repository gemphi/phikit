//! A view: something drawn that has a rectangle, takes events and holds
//! other views. The earlier appkit's `NSView` was one struct every view
//! shared; here it is a trait, so that a stack, a table and a button are
//! each their own type.

use super::{PDraw, PEvent, PPaint, PPoint, PRect};

/// Something drawn that has a rectangle, takes events and holds other
/// views.
pub trait PView: PDraw {
    /// Where the view is, in the coordinates of the view that holds it.
    fn frame(&self) -> PRect;

    /// Put the view somewhere else, or make it another size.
    fn set_frame(&mut self, frame: PRect);

    /// Take an event, its place in the view's own coordinates. `true` when
    /// it was handled, and nobody else is asked; `false` passes it up to
    /// the view that holds this one. A view that handles nothing need not
    /// write this.
    fn respond(&mut self, _event: &PEvent) -> bool {
        false
    }

    /// Called once a frame, before the window is drawn: the moment to take
    /// in what has arrived since, such as more of an answer a model is
    /// writing. `true` while there is more to come, which has the screen
    /// draw another frame. A view that changes only when a hand does
    /// something need not write this.
    fn tick(&mut self) -> bool {
        false
    }

    /// What it watches that may change though nothing of it moves, such
    /// as who is on a line: a number that is another one once that
    /// changed. A view that says one is asked again on the theme's beat
    /// (`screen.beat`), and the window is drawn again only when the
    /// number is another, so that waiting costs next to nothing. A view
    /// that watches nothing says nothing, and need not write this.
    fn beat(&self) -> Option<u64> {
        None
    }

    /// Take a word from the window's own furniture, such as `begin` from
    /// a row of the activity bar: something only the app can do. `true`
    /// when this view did it. A view that does nothing of the kind need
    /// not write this.
    fn tell(&mut self, _word: &str) -> bool {
        false
    }

    /// A menu it floats beside one of its controls: drawn by the stage
    /// last, over everything and past its own rectangle, as the web's
    /// More opens. The control, in the window, and the rows; none while
    /// it floats none.
    fn float(&self) -> Option<(PRect, Vec<crate::pui::block::PItem>)> {
        None
    }

    /// The row of its floating menu that was picked, by its place in the
    /// rows; none when a press elsewhere or Escape put it away. `true`
    /// when that changed something.
    fn floated(&mut self, _row: Option<usize>) -> bool {
        false
    }

    /// It is a page of the trail, and now shows the record of that id
    /// (`window/trail.rs`): a person, a host. Everything it shows is that
    /// record's, its top too. `true` when it took it.
    fn visit(&mut self, _id: &str) -> bool {
        false
    }

    /// What it shows, in a few words, for the caption's middle: the
    /// room, the page. Nothing for a view that names nothing; the space
    /// shown is named then.
    fn title(&self) -> Option<String> {
        None
    }

    /// A swipe across it: on to the next (`1`, the finger went left) or
    /// back to the one before (`-1`, it went right), as tabs and sliders
    /// step. `true` when it took it; a page that does not take a swipe
    /// to the right goes back.
    fn swipe(&mut self, _way: i32) -> bool {
        false
    }

    /// Where a press on it does something, in the window: the pointer
    /// is a hand there. A view that says nothing has the pointer as it
    /// is everywhere.
    fn hand(&self) -> Vec<PRect> {
        Vec::new()
    }

    /// Where it is resized from, in the window: the edges between its
    /// columns (`PSplit`), where the pointer is the resize cursor.
    fn edge(&self) -> Vec<PRect> {
        Vec::new()
    }

    /// Whether it holds the pointer: a drag it began on a press. While
    /// it does, every move and the let-go come to it, wherever they are.
    fn holds(&self) -> bool {
        false
    }

    /// The views it holds, the lowest first: a later one is drawn over an
    /// earlier one, and is asked first when the pointer is over both.
    fn child_list(&self) -> &[Box<dyn PView>] {
        &[]
    }

    fn child_list_mut(&mut self) -> &mut [Box<dyn PView>] {
        &mut []
    }
}

/// Draw a view and everything in it. `origin` is where the view's parent
/// has its top left in the window.
pub fn show(view: &dyn PView, paint: &mut dyn PPaint, origin: PPoint) {
    let own = origin.plus(view.frame().origin);
    view.draw(paint, own);
    view.child_list().iter().for_each(|child| show(child.as_ref(), paint, own));
}

/// Send an event to a view. An event with a place goes to the innermost
/// view under it, and is passed up from there until somebody handles it;
/// a view that the pointer is not over is not asked. A key goes to the
/// view itself, since nothing here says yet who is listening. `true` when
/// it was handled.
///
/// The event's place is in the coordinates of the view's parent, as the
/// view's frame is; `respond` gets it in the view's own.
pub fn send(view: &mut dyn PView, event: &PEvent) -> bool {
    let frame = view.frame();
    let Some(at) = event.at() else {
        return view.respond(event);
    };
    if !frame.contains(at) {
        return false;
    }
    let own = event.seen_from(frame.origin);
    let taken = view.child_list_mut().iter_mut().rev().any(|child| send(child.as_mut(), &own));
    taken || view.respond(&own)
}
