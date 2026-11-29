//! The phone's one screen, as large as the surface the app was given.

use std::sync::Mutex;

use gpui::{Bounds, DisplayId, Pixels, PlatformDisplay, Point, Size};

#[derive(Debug)]
pub struct MobileDisplay {
    uuid: uuid::Uuid,
    size: Mutex<Size<Pixels>>,
}

impl MobileDisplay {
    pub fn new(size: Size<Pixels>) -> Self {
        Self { uuid: uuid::Uuid::new_v4(), size: Mutex::new(size) }
    }

    /// The screen turned, or the app was given another part of it.
    pub fn set(&self, size: Size<Pixels>) {
        _ = self.size.lock().map(|mut held| *held = size);
    }
}

impl PlatformDisplay for MobileDisplay {
    fn id(&self) -> DisplayId {
        DisplayId::new(1)
    }

    fn uuid(&self) -> anyhow::Result<uuid::Uuid> {
        Ok(self.uuid)
    }

    fn bounds(&self) -> Bounds<Pixels> {
        let size = self.size.lock().map(|size| *size).unwrap_or_default();
        Bounds { origin: Point::default(), size }
    }

    fn default_bounds(&self) -> Bounds<Pixels> {
        self.bounds()
    }
}
