//! A game position (Catanatron's State and Board). Copying one is a memcpy
//! plus a reference count: everything that changes lives in fixed arrays.

use std::sync::Arc;

use crate::board::{Map, EDGES, NODES};
use crate::dice::Dice;

pub const MAX_PLAYERS: usize = 4;
const MAX_COMPONENTS: usize = 32;
/// Empty slot for a building or road.
pub const NONE: u8 = 255;

// Indexes in DEVELOPMENT_CARDS.
pub const KNIGHT: usize = 0;
pub const YEAR_OF_PLENTY: usize = 1;
pub const MONOPOLY: usize = 2;
pub const ROAD_BUILDING: usize = 3;
pub const VICTORY_POINT: usize = 4;

/// A short list with a fixed capacity.
#[derive(Clone, Copy)]
pub struct List<T: Copy + Default, const N: usize> {
    items: [T; N],
    len: u8,
}

impl<T: Copy + Default, const N: usize> Default for List<T, N> {
    fn default() -> Self {
        List { items: [T::default(); N], len: 0 }
    }
}

impl<T: Copy + Default + PartialEq, const N: usize> List<T, N> {
    pub fn as_slice(&self) -> &[T] {
        &self.items[..self.len as usize]
    }
    pub fn as_mut_slice(&mut self) -> &mut [T] {
        &mut self.items[..self.len as usize]
    }
    pub fn len(&self) -> usize {
        self.len as usize
    }
    pub fn push(&mut self, item: T) {
        self.items[self.len as usize] = item;
        self.len += 1;
    }
    /// Removes the item at ``i``, keeping the order of the rest.
    pub fn remove(&mut self, i: usize) -> T {
        let item = self.items[i];
        self.items.copy_within(i + 1..self.len as usize, i);
        self.len -= 1;
        item
    }
    pub fn pop(&mut self) -> Option<T> {
        (self.len > 0).then(|| {
            self.len -= 1;
            self.items[self.len as usize]
        })
    }
}

#[derive(Clone, Copy, Default)]
pub struct Player {
    pub vps: i16,
    pub actual_vps: i16,
    pub roads_available: i16,
    pub settlements_available: i16,
    pub cities_available: i16,
    pub has_road: bool,
    pub has_army: bool,
    pub has_rolled: bool,
    pub played_dev_in_turn: bool,
    pub longest_road_length: i16,
    pub owned_at_start: [bool; 4],
    pub hand: [i16; 5],
    pub devs: [i16; 5],
    pub played: [i16; 5],
    /// Node ids in the order built.
    pub settlements: List<u8, 5>,
    pub cities: List<u8, 4>,
    /// Edges with a road of this player.
    pub roads: u128,
    /// Connected road networks, as node masks (order matters, as in Python).
    pub components: List<u64, MAX_COMPONENTS>,
}

impl Player {
    pub fn num_cards(&self) -> i16 {
        self.hand.iter().sum()
    }
    pub fn num_devs(&self) -> i16 {
        self.devs.iter().sum()
    }
    pub fn holds(&self, cost: &[i16; 5]) -> bool {
        (0..5).all(|r| self.hand[r] >= cost[r])
    }
    pub fn can_play(&self, card: usize) -> bool {
        !self.played_dev_in_turn && self.devs[card] >= 1 && self.owned_at_start[card]
    }
    /// Nodes of all road networks.
    pub fn network(&self) -> u64 {
        self.components.as_slice().iter().fold(0, |a, &c| a | c)
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Prompt {
    InitialSettlement,
    InitialRoad,
    PlayTurn,
    Discard,
    MoveRobber,
    DecideTrade,
    DecideAcceptees,
}

pub const PROMPTS: [Prompt; 7] = [
    Prompt::InitialSettlement,
    Prompt::InitialRoad,
    Prompt::PlayTurn,
    Prompt::Discard,
    Prompt::MoveRobber,
    Prompt::DecideTrade,
    Prompt::DecideAcceptees,
];

#[derive(Clone)]
pub struct State {
    pub map: Arc<Map>,
    pub num_players: usize,
    pub vps_to_win: i16,
    pub discard_limit: i16,
    pub friendly_robber: bool,
    /// Balanced dice; None for ordinary dice.
    pub dice: Option<Dice>,
    pub players: [Player; MAX_PLAYERS],
    pub bank: [i16; 5],
    /// Development cards left; the next one drawn is the last.
    pub deck: List<u8, 25>,
    /// Owner of the building on each node, or NONE.
    pub building: [u8; NODES],
    /// Nodes with a city.
    pub city_mask: u64,
    /// Nodes with any building.
    pub built: u64,
    /// Edges with a road.
    pub road_mask: u128,
    /// Nodes where a settlement is still allowed by the distance rule.
    pub buildable: u64,
    /// (seat, length) in the order Python's road_lengths dict got its keys.
    pub road_lengths: List<(u8, i16), MAX_PLAYERS>,
    /// Holder of the longest road, or NONE.
    pub road_color: u8,
    pub road_length: i16,
    pub robber: u8,
    pub num_turns: i32,
    pub current_player: usize,
    pub current_turn: usize,
    pub prompt: Prompt,
    pub initial_phase: bool,
    pub discarding: bool,
    pub discard_counts: [i16; MAX_PLAYERS],
    pub moving_knight: bool,
    pub road_building: bool,
    pub free_roads: i16,
    pub resolving_trade: bool,
    pub trade: [i16; 11],
    pub acceptees: [bool; MAX_PLAYERS],
}

impl State {
    /// An empty position on this map.
    pub fn empty(map: Arc<Map>, num_players: usize) -> State {
        State {
            map,
            num_players,
            vps_to_win: 10,
            discard_limit: 7,
            friendly_robber: false,
            dice: None,
            players: [Player::default(); MAX_PLAYERS],
            bank: [0; 5],
            deck: List::default(),
            building: [NONE; NODES],
            city_mask: 0,
            built: 0,
            road_mask: 0,
            buildable: 0,
            road_lengths: List::default(),
            road_color: NONE,
            road_length: 0,
            robber: 0,
            num_turns: 0,
            current_player: 0,
            current_turn: 0,
            prompt: Prompt::InitialSettlement,
            initial_phase: true,
            discarding: false,
            discard_counts: [0; MAX_PLAYERS],
            moving_knight: false,
            road_building: false,
            free_roads: 0,
            resolving_trade: false,
            trade: [0; 11],
            acceptees: [false; MAX_PLAYERS],
        }
    }

    pub fn road_owner(&self, edge: usize) -> u8 {
        debug_assert!(edge < EDGES);
        (0..self.num_players)
            .find(|&p| self.players[p].roads >> edge & 1 == 1)
            .map_or(NONE, |p| p as u8)
    }

    /// Nodes with a building of someone other than ``seat``.
    pub fn enemy_nodes(&self, seat: usize) -> u64 {
        self.built & !self.own_nodes(seat)
    }

    pub fn own_nodes(&self, seat: usize) -> u64 {
        let p = &self.players[seat];
        p.settlements.as_slice().iter().chain(p.cities.as_slice()).fold(0, |m, &n| m | 1 << n)
    }

    pub fn winner(&self) -> Option<usize> {
        (0..self.num_players).rev().find(|&p| self.players[p].actual_vps >= self.vps_to_win)
    }
}
