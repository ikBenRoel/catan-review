//! Dice and stolen cards. Rust has its own generator; for comparisons with
//! Python the outcomes Python got are fed in instead.

use std::collections::VecDeque;

#[derive(Clone)]
pub enum Chance {
    /// xoshiro256** streams: dice (incl. balanced-dice draws) and steals apart,
    /// so a divergence in one does not shift the other. ``policy`` is for the
    /// optional noisy playout policy only (E24), so it never shifts either.
    Random { dice: [u64; 4], steal: [u64; 4], policy: [u64; 4] },
    /// Recorded outcomes: die faces and stolen resource indexes, in order.
    Tape(VecDeque<u8>),
}

impl Chance {
    pub fn seeded(seed: u64) -> Chance {
        Chance::Random {
            dice: Self::spread(seed),
            steal: Self::spread(seed ^ 0x5354_4541_4c00_0000),
            policy: Self::spread(seed ^ 0x504f_4c49_4359_0000),
        }
    }

    fn spread(seed: u64) -> [u64; 4] {
        let mut x = seed;
        let mut next = || {
            // splitmix64 spreads the seed over the state
            x = x.wrapping_add(0x9e3779b97f4a7c15);
            let mut z = x;
            z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
            z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
            z ^ (z >> 31)
        };
        [next(), next(), next(), next()]
    }

    /// A copy for looking ahead, so the real streams stay untouched. None for
    /// a tape: recorded outcomes include the look-ahead draws, so it is shared.
    pub fn fork(&self) -> Option<Chance> {
        match self {
            Chance::Random { .. } => Some(self.clone()),
            Chance::Tape(_) => None,
        }
    }

    fn next(s: &mut [u64; 4]) -> u64 {
        let result = s[1].wrapping_mul(5).rotate_left(7).wrapping_mul(9);
        let t = s[1] << 17;
        s[2] ^= s[0];
        s[3] ^= s[1];
        s[1] ^= s[2];
        s[0] ^= s[3];
        s[2] ^= t;
        s[3] = s[3].rotate_left(45);
        result
    }

    /// Uniform in 0..n (Lemire's method, without bias).
    fn below(s: &mut [u64; 4], n: u32) -> u32 {
        loop {
            let m = (Self::next(s) >> 32) * n as u64;
            if (m as u32) >= n.wrapping_neg() % n {
                return (m >> 32) as u32;
            }
        }
    }

    fn recorded(tape: &mut VecDeque<u8>) -> u8 {
        tape.pop_front().expect("the recorded chance outcomes ran out")
    }

    /// Uniform in [0, 1); only for drawing, never from a tape.
    pub fn fraction(&mut self) -> f64 {
        match self {
            Chance::Random { dice, .. } => (Self::next(dice) >> 11) as f64 / (1u64 << 53) as f64,
            Chance::Tape(_) => panic!("a tape holds outcomes, not fractions"),
        }
    }

    /// Uniform in 0..n; only for drawing, never from a tape.
    pub fn index(&mut self, n: u32) -> u32 {
        match self {
            Chance::Random { dice, .. } => Self::below(dice, n),
            Chance::Tape(_) => panic!("a tape holds outcomes, not indexes"),
        }
    }

    /// Uniform in [0, 1) from the policy stream; None for a tape.
    pub fn policy_unit(&mut self) -> Option<f64> {
        match self {
            Chance::Random { policy, .. } => Some((Self::next(policy) >> 11) as f64 / (1u64 << 53) as f64),
            Chance::Tape(_) => None,
        }
    }

    /// Uniform in 0..n from the policy stream; None for a tape.
    pub fn policy_below(&mut self, n: u32) -> Option<u32> {
        match self {
            Chance::Random { policy, .. } => Some(Self::below(policy, n)),
            Chance::Tape(_) => None,
        }
    }

    pub fn die(&mut self) -> u8 {
        match self {
            Chance::Random { dice, .. } => Self::below(dice, 6) as u8 + 1,
            Chance::Tape(t) => Self::recorded(t),
        }
    }

    /// A random card from a hand with at least one card, as resource index.
    pub fn steal(&mut self, hand: &[i16; 5]) -> usize {
        match self {
            Chance::Random { steal, .. } => {
                let total: i16 = hand.iter().sum();
                let mut pick = Self::below(steal, total as u32) as i16;
                (0..5)
                    .find(|&r| {
                        pick -= hand[r];
                        pick < 0
                    })
                    .expect("empty hand")
            }
            Chance::Tape(t) => {
                let r = Self::recorded(t) as usize;
                assert!(hand[r] > 0, "recorded stolen card is not in the hand");
                r
            }
        }
    }
}
