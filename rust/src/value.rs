//! Catanatron's value function (``base_fn``) and the bot that maximizes it.
//! Sums are done in the same order and the same way as in Python, so that
//! equally good moves stay equally good.

use crate::actions::Action;
use crate::board::{bits, py_sum};
use crate::chance::Chance;
use crate::state::*;

// DEFAULT_WEIGHTS; reachable_production_0 weighs nothing and is left out.
const PUBLIC_VPS: f64 = 3e14;
const PRODUCTION: f64 = 1e8;
const ENEMY_PRODUCTION: f64 = -1e8;
const NUM_TILES: f64 = 1.0;
const REACHABLE_PRODUCTION_1: f64 = 1e4;
const BUILDABLE_NODES: f64 = 1e3;
const LONGEST_ROAD: f64 = 10.0;
const HAND_SYNERGY: f64 = 1e2;
const HAND_RESOURCES: f64 = 1.0;
const DISCARD_PENALTY: f64 = -5.0;
const HAND_DEVS: f64 = 10.0;
const ARMY_SIZE: f64 = 10.1;

/// Resources in the order value_production adds them: WHEAT, ORE, SHEEP,
/// WOOD, BRICK.
const SUM_ORDER: [usize; 5] = [3, 4, 2, 0, 1];

impl State {
    /// What a player's buildings yield with the robber where it is.
    fn production(&self, seat: usize, include_variety: bool) -> f64 {
        let robber = self.robber as usize;
        let robbed = &self.map.tiles[robber];
        let p = &self.players[seat];
        let mut yields = [0.0f64; 5];
        for (list, factor) in [(p.settlements.as_slice(), 1.0), (p.cities.as_slice(), 2.0)] {
            for &n in list {
                let n = n as usize;
                let blocked = self.map.node_tiles[n].contains(&(robber as u8));
                for (r, total) in yields.iter_mut().enumerate() {
                    let y = if blocked && robbed.resource == r as i8 {
                        self.map.production_without(n, r, robber)
                    } else {
                        self.map.node_effective[n][r]
                    };
                    *total += factor * y;
                }
            }
        }
        let sum = py_sum(SUM_ORDER.map(|r| yields[r]));
        if !include_variety {
            return sum;
        }
        let variety = yields.iter().filter(|&&y| y != 0.0).count();
        sum + (variety * 4) as f64 * (2.778 / 100.0)
    }

    /// Yield of the spots within one road of the player's network.
    fn reachable_production(&self, seat: usize) -> f64 {
        let zero = self.players[seat].network();
        let own_roads = self.players[seat].roads;
        let enemy_roads = self.road_mask & !own_roads;
        let mut reached = zero;
        for n in bits((zero & !self.enemy_nodes(seat)) as u128) {
            if self.map.node_edges[n] & enemy_roads == 0 {
                reached |= self.map.neighbor_mask[n];
            } else {
                for &(next, edge) in &self.map.neighbors[n] {
                    if enemy_roads >> edge & 1 == 0 {
                        reached |= 1 << next;
                    }
                }
            }
        }
        let spots = reached & (self.own_nodes(seat) | self.buildable);
        let mut yields = [0.0f64; 5];
        for n in bits(spots as u128) {
            for (total, y) in yields.iter_mut().zip(self.map.node_production[n]) {
                *total += y;
            }
        }
        py_sum(yields)
    }

    /// How good the position looks for ``seat``.
    pub fn value(&self, seat: usize) -> f64 {
        let p = &self.players[seat];
        let production = self.production(seat, true);
        let enemy_production = self.production((seat + 1) % self.num_players, false);

        let wheat = p.hand[3];
        let ore = p.hand[4];
        let to_city = ((2 - wheat).max(0) + (3 - ore).max(0)) as f64 / 5.0;
        let to_settlement =
            ((1 - wheat).max(0) + (1 - p.hand[2]).max(0) + (1 - p.hand[1]).max(0) + (1 - p.hand[0]).max(0)) as f64 / 4.0;
        let synergy = (2.0 - to_city - to_settlement) / 2.0;

        let cards = p.num_cards();
        let discard = if cards > self.discard_limit { DISCARD_PENALTY } else { 0.0 };

        let mut tiles = 0u32;
        for n in bits(self.own_nodes(seat) as u128) {
            for &t in &self.map.node_tiles[n] {
                tiles |= 1 << t;
            }
        }
        let buildable = (p.network() & self.buildable).count_ones();
        let road_factor = if buildable == 0 { LONGEST_ROAD } else { 0.1 };

        p.vps as f64 * PUBLIC_VPS
            + production * PRODUCTION
            + enemy_production * ENEMY_PRODUCTION
            + self.reachable_production(seat) * REACHABLE_PRODUCTION_1
            + synergy * HAND_SYNERGY
            + buildable as f64 * BUILDABLE_NODES
            + tiles.count_ones() as f64 * NUM_TILES
            + cards as f64 * HAND_RESOURCES
            + discard
            + p.longest_road_length as f64 * road_factor
            + p.num_devs() as f64 * HAND_DEVS
            + p.played[KNIGHT] as f64 * ARMY_SIZE
    }

    /// The value bot's choice among ``actions`` (the playable ones): the first
    /// with the highest value after playing it. Looking ahead uses up chance
    /// from a tape (as in Python, where the copies share the game's random
    /// stream); with random chance it works on a fork and uses up nothing.
    pub fn decide(&self, actions: &[Action], chance: &mut Chance) -> Action {
        if actions.len() == 1 {
            return actions[0];
        }
        let seat = self.current_player;
        let mut best = actions[0];
        let mut best_value = f64::NEG_INFINITY;
        for action in actions {
            let mut next = self.clone();
            // Random: look ahead on a copy of the streams (same for every option);
            // a tape is shared, as its recorded outcomes include these draws
            match chance.fork() {
                Some(mut fork) => next.apply(action, None, &mut fork),
                None => next.apply(action, None, chance),
            }
            let value = next.value(seat);
            if value > best_value {
                best_value = value;
                best = *action;
            }
        }
        best
    }

    /// Like ``decide``, but with probability ``eps`` (a coin from the policy
    /// stream) plays a noisy move instead: any playable action (Uniform) or one
    /// of the three best by value (Top3). With ``eps`` 0, one action or a tape
    /// it is exactly ``decide`` and draws nothing from the policy stream.
    pub fn decide_noisy(&self, actions: &[Action], chance: &mut Chance, eps: f64, mode: Noise) -> Action {
        if eps <= 0.0 || actions.len() == 1 {
            return self.decide(actions, chance);
        }
        let coin = match chance.policy_unit() {
            Some(c) => c,
            None => return self.decide(actions, chance),
        };
        if coin >= eps {
            return self.decide(actions, chance);
        }
        match mode {
            Noise::Uniform => actions[chance.policy_below(actions.len() as u32).unwrap() as usize],
            Noise::Top3 => {
                let seat = self.current_player;
                let mut scored: Vec<(f64, usize)> = actions
                    .iter()
                    .enumerate()
                    .map(|(i, action)| {
                        let mut next = self.clone();
                        let mut fork = chance.fork().expect("random chance");
                        next.apply(action, None, &mut fork);
                        (next.value(seat), i)
                    })
                    .collect();
                // best first, earlier action first among equals
                scored.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap_or(std::cmp::Ordering::Equal).then(a.1.cmp(&b.1)));
                scored.truncate(3);
                let pick = chance.policy_below(scored.len() as u32).unwrap() as usize;
                actions[scored[pick].1]
            }
        }
    }
}

/// How a noisy playout policy strays from the value bot (E24).
#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Noise {
    Uniform,
    Top3,
}
