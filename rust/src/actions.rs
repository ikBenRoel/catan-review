//! Which moves there are (Catanatron's models/actions.py), in the order of
//! review/reference/canonical.py.

use crate::board::bits;
use crate::state::*;

// Kinds, numbered like Catanatron's ActionType.
pub const ROLL: u8 = 0;
pub const MOVE_ROBBER: u8 = 1;
pub const DISCARD: u8 = 2;
pub const BUILD_ROAD: u8 = 3;
pub const BUILD_SETTLEMENT: u8 = 4;
pub const BUILD_CITY: u8 = 5;
pub const BUY_DEV: u8 = 6;
pub const PLAY_KNIGHT: u8 = 7;
pub const PLAY_YEAR_OF_PLENTY: u8 = 8;
pub const PLAY_MONOPOLY: u8 = 9;
pub const PLAY_ROAD_BUILDING: u8 = 10;
pub const MARITIME_TRADE: u8 = 11;
pub const OFFER_TRADE: u8 = 12;
pub const ACCEPT_TRADE: u8 = 13;
pub const REJECT_TRADE: u8 = 14;
pub const CONFIRM_TRADE: u8 = 15;
pub const CANCEL_TRADE: u8 = 16;
pub const END_TURN: u8 = 17;

pub const ROAD_COST: [i16; 5] = [1, 1, 0, 0, 0];
pub const SETTLEMENT_COST: [i16; 5] = [1, 1, 1, 1, 0];
pub const CITY_COST: [i16; 5] = [0, 0, 0, 2, 3];
pub const DEV_COST: [i16; 5] = [0, 0, 1, 1, 1];

/// A move; ``value`` is encoded as in rust_bridge.encode.
#[derive(Clone, Copy, PartialEq, Eq)]
pub struct Action {
    pub seat: u8,
    pub kind: u8,
    len: u8,
    value: [i16; 11],
}

impl Action {
    pub fn new(seat: usize, kind: u8, value: &[i16]) -> Action {
        let mut v = [0; 11];
        v[..value.len()].copy_from_slice(value);
        Action { seat: seat as u8, kind, len: value.len() as u8, value: v }
    }
    pub fn value(&self) -> &[i16] {
        &self.value[..self.len as usize]
    }
}

impl State {
    pub fn playable_actions(&self, out: &mut Vec<Action>) {
        out.clear();
        let c = self.current_player;
        let p = &self.players[c];
        let act = |kind, value: &[i16]| Action::new(c, kind, value);
        match self.prompt {
            Prompt::InitialSettlement => {
                for n in bits(self.buildable as u128) {
                    out.push(act(BUILD_SETTLEMENT, &[n as i16]));
                }
            }
            Prompt::InitialRoad => {
                let last = *p.settlements.as_slice().last().expect("no settlement yet");
                self.road_moves(c, self.buildable_edges(c) & self.map.node_edges[last as usize], out);
            }
            Prompt::MoveRobber => self.robber_moves(c, out),
            Prompt::PlayTurn => {
                if self.road_building {
                    self.road_building_moves(c, false, out);
                    return;
                }
                if p.can_play(YEAR_OF_PLENTY) {
                    self.year_of_plenty_moves(c, out);
                }
                if p.can_play(MONOPOLY) {
                    for r in 0..5 {
                        out.push(act(PLAY_MONOPOLY, &[r]));
                    }
                }
                if p.can_play(KNIGHT) {
                    out.push(act(PLAY_KNIGHT, &[]));
                }
                if p.can_play(ROAD_BUILDING) && self.has_road_move(c) {
                    out.push(act(PLAY_ROAD_BUILDING, &[]));
                }
                if !p.has_rolled {
                    out.push(act(ROLL, &[]));
                    return;
                }
                out.push(act(END_TURN, &[]));
                self.road_building_moves(c, true, out);
                if p.holds(&SETTLEMENT_COST) && p.settlements_available > 0 {
                    for n in bits((p.network() & self.buildable) as u128) {
                        out.push(act(BUILD_SETTLEMENT, &[n as i16]));
                    }
                }
                if p.holds(&CITY_COST) && p.cities_available > 0 {
                    for &n in p.settlements.as_slice() {
                        out.push(act(BUILD_CITY, &[n as i16]));
                    }
                }
                if p.holds(&DEV_COST) && self.deck.len() > 0 {
                    out.push(act(BUY_DEV, &[]));
                }
                self.maritime_moves(c, out);
            }
            Prompt::Discard => {
                if self.discard_counts[c] > 0 {
                    for r in 0..5 {
                        if p.hand[r] > 0 {
                            out.push(act(DISCARD, &[r as i16]));
                        }
                    }
                }
            }
            Prompt::DecideTrade => {
                out.push(act(REJECT_TRADE, &self.trade));
                let asked: [i16; 5] = self.trade[5..10].try_into().unwrap();
                if p.holds(&asked) {
                    out.push(act(ACCEPT_TRADE, &self.trade));
                }
            }
            Prompt::DecideAcceptees => {
                out.push(act(CANCEL_TRADE, &[]));
                for other in 0..self.num_players {
                    if self.acceptees[other] {
                        let mut value = self.trade;
                        value[10] = other as i16;
                        out.push(act(CONFIRM_TRADE, &value));
                    }
                }
            }
        }
    }

    /// Uncoloured edges touching the player's road networks.
    pub fn buildable_edges(&self, seat: usize) -> u128 {
        let mut edges = 0u128;
        // A network can list an enemy building it was cut at; no road goes on from there.
        for n in bits((self.players[seat].network() & !self.enemy_nodes(seat)) as u128) {
            edges |= self.map.node_edges[n];
        }
        edges & !self.road_mask
    }

    fn road_moves(&self, seat: usize, edges: u128, out: &mut Vec<Action>) {
        for e in bits(edges) {
            let (a, b) = self.map.edges[e];
            out.push(Action::new(seat, BUILD_ROAD, &[a as i16, b as i16]));
        }
    }

    fn road_building_moves(&self, seat: usize, check_money: bool, out: &mut Vec<Action>) {
        let p = &self.players[seat];
        if p.roads_available > 0 && (!check_money || p.holds(&ROAD_COST)) {
            self.road_moves(seat, self.buildable_edges(seat), out);
        }
    }

    pub fn has_road_move(&self, seat: usize) -> bool {
        self.players[seat].roads_available > 0 && self.buildable_edges(seat) != 0
    }

    fn year_of_plenty_moves(&self, seat: usize, out: &mut Vec<Action>) {
        // (first card, second card or -1); sorting gives the canonical order
        let mut options: Vec<(i16, i16)> = Vec::with_capacity(20);
        for i in 0..5 {
            for j in i..5 {
                let enough = if i == j { self.bank[i] >= 2 } else { self.bank[i] >= 1 && self.bank[j] >= 1 };
                if enough {
                    options.push((i as i16, j as i16));
                } else {
                    for r in [i, j] {
                        if self.bank[r] >= 1 {
                            options.push((r as i16, -1));
                        }
                    }
                }
            }
        }
        options.sort_unstable();
        options.dedup();
        for (a, b) in options {
            let cards = [a, b];
            out.push(Action::new(seat, PLAY_YEAR_OF_PLENTY, &cards[..if b < 0 { 1 } else { 2 }]));
        }
    }

    fn robber_moves(&self, seat: usize, out: &mut Vec<Action>) {
        let start = out.len();
        for (t, tile) in self.map.tiles.iter().enumerate() {
            if t == self.robber as usize {
                continue;
            }
            let mut victims = [false; MAX_PLAYERS];
            for &n in &tile.nodes {
                let owner = self.building[n as usize];
                if owner != NONE && owner as usize != seat && self.players[owner as usize].num_cards() >= 1 {
                    victims[owner as usize] = true;
                }
            }
            if victims == [false; MAX_PLAYERS] {
                out.push(Action::new(seat, MOVE_ROBBER, &[t as i16, -1]));
            } else {
                for v in (0..MAX_PLAYERS).filter(|&v| victims[v]) {
                    out.push(Action::new(seat, MOVE_ROBBER, &[t as i16, v as i16]));
                }
            }
        }
        if self.friendly_robber {
            let allowed = |a: &Action| {
                self.map.tiles[a.value()[0] as usize].nodes.iter().all(|&n| {
                    let owner = self.building[n as usize];
                    owner == NONE || owner as usize == seat || self.players[owner as usize].vps >= 3
                })
            };
            if out[start..].iter().any(allowed) {
                out.retain(allowed);
            }
        }
    }

    fn maritime_moves(&self, seat: usize, out: &mut Vec<Action>) {
        let own = self.own_nodes(seat);
        let mut rates = [4usize; 5];
        for &(resource, nodes) in &self.map.ports {
            if resource < 0 && nodes & own != 0 {
                rates = [3; 5];
            }
        }
        for &(resource, nodes) in &self.map.ports {
            if resource >= 0 && nodes & own != 0 {
                rates[resource as usize] = 2;
            }
        }
        for give in 0..5 {
            if (self.players[seat].hand[give] as i32) < rates[give] as i32 {
                continue;
            }
            for get in 0..5 {
                if get != give && self.bank[get] > 0 {
                    let mut value = [-1i16; 5];
                    value[..rates[give]].fill(give as i16);
                    value[4] = get as i16;
                    out.push(Action::new(seat, MARITIME_TRADE, &value));
                }
            }
        }
    }
}
