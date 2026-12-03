//! Colonist-style balanced dice, the same as
//! catanatron/models/dice_controller_balanced.py (from PeterLP123/catanatron-1v1,
//! GPL-3.0-or-later): 36 outcomes drawn without replacement, recently rolled
//! totals made less likely, and sevens evened out between the players.

use crate::chance::Chance;
use crate::state::MAX_PLAYERS;

const RESHUFFLE_BELOW: u32 = 13;
const RECENT_REDUCTION: f64 = 0.34;
const STREAK_REDUCTION: f64 = 0.4;
const MEMORY: usize = 5;
const SEVEN: usize = 5; // index of total 7

#[derive(Clone, Copy)]
pub struct Dice {
    /// Per total 2-12: the pairs still in the deck, as a mask of the first die.
    pub left: [u8; 11],
    /// Per total: how often it is among the last rolls.
    pub recent: [i16; 11],
    /// The last totals as indexes, oldest first.
    pub last: [u8; MEMORY],
    pub last_len: u8,
    /// Seat that rolled the latest seven (-1: nobody) and how many in a row.
    pub streak_seat: i16,
    pub streak: i16,
    /// Sevens per seat; -1 until the seat has rolled.
    pub sevens: [i16; MAX_PLAYERS],
}

/// All pairs of total ``index + 2``.
fn full(index: usize) -> u8 {
    let total = index + 2;
    (1..=6).filter(|&a| total > a && total - a <= 6).fold(0, |m, a| m | 1 << a)
}

impl Dice {
    pub fn new() -> Dice {
        let mut left = [0; 11];
        (0..11).for_each(|i| left[i] = full(i));
        Dice { left, recent: [0; 11], last: [0; MEMORY], last_len: 0, streak_seat: -1, streak: 0, sevens: [-1; MAX_PLAYERS] }
    }

    fn cards(&self) -> u32 {
        self.left.iter().map(|m| m.count_ones()).sum()
    }

    fn prepare(&mut self, seat: usize) {
        self.sevens[seat] = self.sevens[seat].max(0);
        if self.cards() < RESHUFFLE_BELOW {
            (0..11).for_each(|i| self.left[i] = full(i));
        }
    }

    /// The relative odds of totals 2-12 for the next roll of ``seat``.
    pub fn weights(&self, seat: usize, players: usize) -> [f64; 11] {
        let mut d = *self;
        d.prepare(seat);
        let cards = d.cards() as f64;
        let mut w = [0.0f64; 11];
        for i in 0..11 {
            w[i] = d.left[i].count_ones() as f64 / cards;
            w[i] *= 1.0 - d.recent[i] as f64 * RECENT_REDUCTION;
            if w[i] < 0.0 {
                w[i] = 0.0;
            }
        }
        if players >= 2 {
            let sign: i32 = if d.streak_seat == seat as i16 { -1 } else { 1 };
            let streak = STREAK_REDUCTION * d.streak as f64 * sign as f64;
            let seen = d.sevens.iter().filter(|&&s| s >= 0).count();
            let total: i16 = d.sevens.iter().map(|&s| s.max(0)).sum();
            let imbalance = if (total as usize) < seen {
                1.0
            } else {
                let share = d.sevens[seat] as f64 / total as f64;
                let ideal = 1.0 / seen as f64;
                1.0 + (ideal - share) / ideal
            };
            w[SEVEN] *= (1.0 * imbalance + streak).clamp(0.0, 2.0);
        }
        w
    }

    /// Takes in a roll that has happened.
    pub fn record(&mut self, seat: usize, a: i16, b: i16) {
        self.prepare(seat);
        let i = (a + b - 2) as usize;
        self.left[i] &= !(1u8 << a);
        if self.last_len as usize == MEMORY {
            self.recent[self.last[0] as usize] -= 1;
            self.last.copy_within(1.., 0);
            self.last_len -= 1;
        }
        self.last[self.last_len as usize] = i as u8;
        self.last_len += 1;
        self.recent[i] += 1;
        if i == SEVEN {
            self.sevens[seat] += 1;
            if self.streak_seat == seat as i16 {
                self.streak += 1;
            } else {
                self.streak_seat = seat as i16;
                self.streak = 1;
            }
        }
    }

    /// Draws the next roll and takes it in.
    pub fn throw(&mut self, seat: usize, players: usize, chance: &mut Chance) -> (i16, i16) {
        if let Chance::Tape(_) = chance {
            let (a, b) = (chance.die() as i16, chance.die() as i16);
            self.record(seat, a, b);
            return (a, b);
        }
        let w = self.weights(seat, players);
        self.prepare(seat);
        let total: f64 = w.iter().sum();
        let mut pair = (3, 4);
        if total > 0.0 {
            let mut target = chance.fraction() * total;
            for i in 0..11 {
                if target <= w[i] {
                    let mask = self.left[i];
                    if mask != 0 {
                        let mut skip = chance.index(mask.count_ones());
                        for a in 1..=6i16 {
                            if mask >> a & 1 == 1 {
                                if skip == 0 {
                                    pair = (a, i as i16 + 2 - a);
                                    break;
                                }
                                skip -= 1;
                            }
                        }
                    }
                    break;
                }
                target -= w[i];
            }
        }
        self.record(seat, pair.0, pair.1);
        pair
    }

    /// The plain-data form shared with review/rust_bridge.py.
    pub fn to_numbers(&self, players: usize) -> Vec<i16> {
        let mut out: Vec<i16> = self.left.iter().map(|&m| m as i16).collect();
        out.extend(self.recent);
        out.extend([self.streak_seat, self.streak]);
        out.extend(&self.sevens[..players]);
        out.extend(self.last[..self.last_len as usize].iter().map(|&i| i as i16 + 2));
        out
    }

    pub fn from_numbers(v: &[i16], players: usize) -> Result<Dice, String> {
        let fixed = 24 + players;
        if v.len() < fixed || v.len() > fixed + MEMORY {
            return Err("bad snapshot: dice".into());
        }
        let mut d = Dice::new();
        for i in 0..11 {
            if v[i] < 0 || v[i] > 255 || v[i] as u8 & !full(i) != 0 {
                return Err("bad snapshot: dice deck".into());
            }
            d.left[i] = v[i] as u8;
            d.recent[i] = v[11 + i];
        }
        d.streak_seat = v[22];
        d.streak = v[23];
        d.sevens[..players].copy_from_slice(&v[24..fixed]);
        for &total in &v[fixed..] {
            if !(2..=12).contains(&total) {
                return Err("bad snapshot: recent rolls".into());
            }
            d.last[d.last_len as usize] = total as u8 - 2;
            d.last_len += 1;
        }
        Ok(d)
    }
}
