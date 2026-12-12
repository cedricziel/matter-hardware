use std::time::{Duration, Instant};

const RESET_HOLD: Duration = Duration::from_secs(8);

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ButtonEvent {
    MinusDown,
    MinusUp,
    PlusDown,
    PlusUp,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ButtonAction {
    Wake,
    Decrease,
    Increase,
    ToggleMode,
    FactoryReset,
}

#[derive(Default, Debug)]
pub struct ButtonGestures {
    down: [bool; 2],
    chord: bool,
    chord_since: Option<Instant>,
    reset_sent: bool,
}

impl ButtonGestures {
    pub fn handle(&mut self, event: ButtonEvent, now: Instant) -> Option<ButtonAction> {
        let (index, pressed) = match event {
            ButtonEvent::MinusDown => (0, true),
            ButtonEvent::MinusUp => (0, false),
            ButtonEvent::PlusDown => (1, true),
            ButtonEvent::PlusUp => (1, false),
        };
        self.down[index] = pressed;
        if pressed {
            if self.down[0] && self.down[1] && !self.chord {
                self.chord = true;
                self.chord_since = Some(now);
                self.reset_sent = false;
            }
            return Some(ButtonAction::Wake);
        }
        if self.chord {
            self.chord_since = None;
            if !self.down[0] && !self.down[1] {
                self.chord = false;
                return (!self.reset_sent).then_some(ButtonAction::ToggleMode);
            }
            None
        } else if !self.down[0] && !self.down[1] {
            Some(if index == 0 {
                ButtonAction::Decrease
            } else {
                ButtonAction::Increase
            })
        } else {
            None
        }
    }

    pub fn long_hold(&mut self, now: Instant) -> Option<ButtonAction> {
        let held = self.chord
            && self.down[0]
            && self.down[1]
            && self
                .chord_since
                .is_some_and(|since| now.duration_since(since) >= RESET_HOLD);
        if held && !self.reset_sent {
            self.reset_sent = true;
            self.chord_since = None;
            Some(ButtonAction::FactoryReset)
        } else {
            None
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn isolated_button_adjusts_only_when_released() {
        let mut keys = ButtonGestures::default();
        let now = Instant::now();
        assert_eq!(
            keys.handle(ButtonEvent::MinusDown, now),
            Some(ButtonAction::Wake)
        );
        assert_eq!(
            keys.handle(ButtonEvent::MinusUp, now),
            Some(ButtonAction::Decrease)
        );
    }

    #[test]
    fn chord_suppresses_temperature_steps_and_toggles_on_release() {
        let mut keys = ButtonGestures::default();
        let now = Instant::now();
        assert_eq!(
            keys.handle(ButtonEvent::MinusDown, now),
            Some(ButtonAction::Wake)
        );
        assert_eq!(
            keys.handle(ButtonEvent::PlusDown, now),
            Some(ButtonAction::Wake)
        );
        assert_eq!(keys.handle(ButtonEvent::MinusUp, now), None);
        assert_eq!(
            keys.handle(ButtonEvent::PlusUp, now),
            Some(ButtonAction::ToggleMode)
        );
    }

    #[test]
    fn reset_requires_continuous_eight_second_chord() {
        let mut keys = ButtonGestures::default();
        let now = Instant::now();
        keys.handle(ButtonEvent::MinusDown, now);
        keys.handle(ButtonEvent::PlusDown, now);
        assert_eq!(keys.long_hold(now + Duration::from_secs(7)), None);
        assert_eq!(
            keys.long_hold(now + RESET_HOLD),
            Some(ButtonAction::FactoryReset)
        );
        keys.handle(ButtonEvent::MinusUp, now + RESET_HOLD);
        assert_eq!(keys.handle(ButtonEvent::PlusUp, now + RESET_HOLD), None);

        let mut canceled = ButtonGestures::default();
        canceled.handle(ButtonEvent::MinusDown, now);
        canceled.handle(ButtonEvent::PlusDown, now);
        canceled.handle(ButtonEvent::MinusUp, now + Duration::from_secs(2));
        assert_eq!(canceled.long_hold(now + Duration::from_secs(20)), None);
        assert_eq!(
            canceled.handle(ButtonEvent::PlusUp, now + Duration::from_secs(20)),
            Some(ButtonAction::ToggleMode)
        );
    }
}
