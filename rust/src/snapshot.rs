//! The plain-data form of a position, shared with review/rust_bridge.py.

use std::sync::Arc;

use pyo3::prelude::*;

use crate::board::{bits, Map, Tile, EDGES, NODES};
use crate::state::*;

#[derive(Clone, FromPyObject, IntoPyObject)]
#[pyo3(from_item_all)]
pub struct MapData {
    pub edges: Vec<(u8, u8)>,
    pub neighbors: Vec<Vec<u32>>,
    pub tiles: Vec<(i8, i8, f64, Vec<u32>)>,
    pub ports: Vec<(i8, Vec<u32>)>,
}

#[derive(FromPyObject, IntoPyObject)]
#[pyo3(from_item_all)]
pub struct Snapshot {
    map: MapData,
    vps_to_win: i16,
    discard_limit: i16,
    friendly_robber: bool,
    dice: Vec<i16>,
    players: Vec<Vec<i16>>,
    bank: Vec<i16>,
    deck: Vec<u32>,
    settlements: Vec<Vec<u32>>,
    cities: Vec<Vec<u32>>,
    buildings: Vec<(u32, u32, u32)>,
    roads: Vec<(u32, u32, u32)>,
    components: Vec<Vec<Vec<u32>>>,
    buildable: Vec<u32>,
    road_lengths: Vec<(u32, i16)>,
    road_color: i32,
    road_length: i16,
    robber: u8,
    num_turns: i32,
    current_player: usize,
    current_turn: usize,
    prompt: usize,
    initial_phase: bool,
    discarding: bool,
    discard_counts: Vec<i16>,
    moving_knight: bool,
    road_building: bool,
    free_roads: i16,
    resolving_trade: bool,
    trade: Vec<i16>,
    acceptees: Vec<bool>,
}

fn check(ok: bool, what: &str) -> Result<(), String> {
    ok.then_some(()).ok_or_else(|| format!("bad snapshot: {what}"))
}

fn mask(nodes: &[u32]) -> Result<u64, String> {
    nodes.iter().try_fold(0u64, |m, &n| {
        check((n as usize) < NODES, "node id")?;
        Ok(m | 1 << n)
    })
}

fn nodes_of(mask: u64) -> Vec<u32> {
    bits(mask as u128).map(|n| n as u32).collect()
}

fn build_map(data: &MapData) -> Result<Map, String> {
    let mut tiles = Vec::new();
    for (resource, number, proba, nodes) in &data.tiles {
        mask(nodes)?;
        tiles.push(Tile {
            resource: *resource,
            number: *number,
            proba: *proba,
            nodes: nodes.iter().map(|&n| n as u8).collect(),
        });
    }
    let ports = data.ports.iter().map(|(r, n)| Ok((*r, mask(n)?))).collect::<Result<_, String>>()?;
    Map::new(&data.edges, &data.neighbors, tiles, ports)
}

fn map_data(map: &Map) -> MapData {
    MapData {
        edges: map.edges.to_vec(),
        neighbors: map.neighbors.iter().map(|l| l.iter().map(|&(n, _)| n as u32).collect()).collect(),
        tiles: map
            .tiles
            .iter()
            .map(|t| (t.resource, t.number, t.proba, t.nodes.iter().map(|&n| n as u32).collect()))
            .collect(),
        ports: map.ports.iter().map(|&(r, m)| (r, nodes_of(m))).collect(),
    }
}

impl Snapshot {
    /// ``map`` reuses an already built map of the same game.
    pub fn to_state(&self, map: Option<Arc<Map>>) -> Result<State, String> {
        let map = match map {
            Some(m) => m,
            None => Arc::new(build_map(&self.map)?),
        };
        let n = self.players.len();
        check((2..=MAX_PLAYERS).contains(&n), "number of players")?;
        check(
            [self.settlements.len(), self.cities.len(), self.components.len(), self.discard_counts.len(), self.acceptees.len()]
                .iter()
                .all(|&l| l == n),
            "one entry per player",
        )?;
        let mut s = State::empty(map, n);
        s.vps_to_win = self.vps_to_win;
        s.discard_limit = self.discard_limit;
        s.friendly_robber = self.friendly_robber;
        if !self.dice.is_empty() {
            s.dice = Some(crate::dice::Dice::from_numbers(&self.dice, n)?);
        }
        for i in 0..n {
            let f: &[i16; 29] = self.players[i].as_slice().try_into().map_err(|_| "bad snapshot: player fields")?;
            let p = &mut s.players[i];
            p.vps = f[0];
            p.actual_vps = f[1];
            p.roads_available = f[2];
            p.settlements_available = f[3];
            p.cities_available = f[4];
            p.has_road = f[5] != 0;
            p.has_army = f[6] != 0;
            p.has_rolled = f[7] != 0;
            p.played_dev_in_turn = f[8] != 0;
            p.longest_road_length = f[9];
            for k in 0..4 {
                p.owned_at_start[k] = f[10 + k] != 0;
            }
            p.hand.copy_from_slice(&f[14..19]);
            p.devs.copy_from_slice(&f[19..24]);
            p.played.copy_from_slice(&f[24..29]);
            check(self.settlements[i].len() <= 5 && self.cities[i].len() <= 4, "buildings per player")?;
            mask(&self.settlements[i])?;
            mask(&self.cities[i])?;
            self.settlements[i].iter().for_each(|&x| p.settlements.push(x as u8));
            self.cities[i].iter().for_each(|&x| p.cities.push(x as u8));
            check(self.components[i].len() <= 32, "road networks per player")?;
            for c in &self.components[i] {
                p.components.push(mask(c)?);
            }
        }
        s.bank = self.bank.as_slice().try_into().map_err(|_| "bad snapshot: bank")?;
        check(self.deck.len() <= 25 && self.deck.iter().all(|&d| d < 5), "deck")?;
        self.deck.iter().for_each(|&d| s.deck.push(d as u8));
        for &(node, seat, city) in &self.buildings {
            check((node as usize) < NODES && (seat as usize) < n, "building")?;
            s.building[node as usize] = seat as u8;
            s.built |= 1 << node;
            s.city_mask |= (city as u64) << node;
        }
        for &(a, b, seat) in &self.roads {
            let e = s.map.edge_index(a as u8, b as u8).ok_or("bad snapshot: road")?;
            check((seat as usize) < n, "road owner")?;
            s.players[seat as usize].roads |= 1 << e;
            s.road_mask |= 1 << e;
        }
        s.buildable = mask(&self.buildable)?;
        check(self.road_lengths.len() <= n, "road lengths")?;
        self.road_lengths.iter().for_each(|&(p, l)| s.road_lengths.push((p as u8, l)));
        s.road_color = if self.road_color < 0 { NONE } else { self.road_color as u8 };
        s.road_length = self.road_length;
        check((self.robber as usize) < s.map.tiles.len(), "robber")?;
        s.robber = self.robber;
        s.num_turns = self.num_turns;
        check(self.current_player < n && self.current_turn < n, "current player")?;
        s.current_player = self.current_player;
        s.current_turn = self.current_turn;
        s.prompt = *PROMPTS.get(self.prompt).ok_or("bad snapshot: prompt")?;
        s.initial_phase = self.initial_phase;
        s.discarding = self.discarding;
        s.discard_counts[..n].copy_from_slice(&self.discard_counts);
        s.moving_knight = self.moving_knight;
        s.road_building = self.road_building;
        s.free_roads = self.free_roads;
        s.resolving_trade = self.resolving_trade;
        s.trade = self.trade.as_slice().try_into().map_err(|_| "bad snapshot: trade")?;
        s.acceptees[..n].copy_from_slice(&self.acceptees);
        Ok(s)
    }

    pub fn from_state(s: &State) -> Snapshot {
        let n = s.num_players;
        let players = &s.players[..n];
        let ids = |l: &[u8]| l.iter().map(|&x| x as u32).collect::<Vec<_>>();
        Snapshot {
            map: map_data(&s.map),
            vps_to_win: s.vps_to_win,
            discard_limit: s.discard_limit,
            friendly_robber: s.friendly_robber,
            dice: s.dice.map_or_else(Vec::new, |d| d.to_numbers(n)),
            players: players
                .iter()
                .map(|p| {
                    let mut f = vec![
                        p.vps,
                        p.actual_vps,
                        p.roads_available,
                        p.settlements_available,
                        p.cities_available,
                        p.has_road as i16,
                        p.has_army as i16,
                        p.has_rolled as i16,
                        p.played_dev_in_turn as i16,
                        p.longest_road_length,
                    ];
                    f.extend(p.owned_at_start.map(|b| b as i16));
                    f.extend(p.hand);
                    f.extend(p.devs);
                    f.extend(p.played);
                    f
                })
                .collect(),
            bank: s.bank.to_vec(),
            deck: ids(s.deck.as_slice()),
            settlements: players.iter().map(|p| ids(p.settlements.as_slice())).collect(),
            cities: players.iter().map(|p| ids(p.cities.as_slice())).collect(),
            buildings: bits(s.built as u128)
                .map(|i| (i as u32, s.building[i] as u32, (s.city_mask >> i & 1) as u32))
                .collect(),
            roads: (0..EDGES)
                .filter(|&e| s.road_mask >> e & 1 == 1)
                .map(|e| (s.map.edges[e].0 as u32, s.map.edges[e].1 as u32, s.road_owner(e) as u32))
                .collect(),
            components: players
                .iter()
                .map(|p| p.components.as_slice().iter().map(|&c| nodes_of(c)).collect())
                .collect(),
            buildable: nodes_of(s.buildable),
            road_lengths: s.road_lengths.as_slice().iter().map(|&(p, l)| (p as u32, l)).collect(),
            road_color: if s.road_color == NONE { -1 } else { s.road_color as i32 },
            road_length: s.road_length,
            robber: s.robber,
            num_turns: s.num_turns,
            current_player: s.current_player,
            current_turn: s.current_turn,
            prompt: PROMPTS.iter().position(|&p| p == s.prompt).unwrap(),
            initial_phase: s.initial_phase,
            discarding: s.discarding,
            discard_counts: s.discard_counts[..n].to_vec(),
            moving_knight: s.moving_knight,
            road_building: s.road_building,
            free_roads: s.free_roads,
            resolving_trade: s.resolving_trade,
            trade: s.trade.to_vec(),
            acceptees: s.acceptees[..n].to_vec(),
        }
    }
}
