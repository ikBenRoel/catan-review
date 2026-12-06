//! The move order of the Python engine as it normally runs, for playing out
//! worlds. Which of two equally good moves the value bot takes changes win
//! chances a lot, so the games have to break ties the way the reviews so far
//! did (see review/reference/review_compare.py).
//!
//! - Road edges come out of a CPython set of node pairs. Their hashes don't
//!   differ between processes, so that order is rebuilt here.
//! - Bank trades, Year of Plenty and robber victims come out of sets whose
//!   order differs per Python process. Here: a random order per world.
//!
//! The comparisons move by move use the fixed order of canonical.py instead.

use crate::actions::*;
use crate::board::bits;
use crate::state::State;

/// CPython's hash of a tuple of two small ints.
fn pair_hash(a: u8, b: u8) -> u64 {
    const P1: u64 = 11400714785074694791;
    const P2: u64 = 14029467366897019727;
    const P5: u64 = 2870177450012600261;
    let mut acc = P5;
    for lane in [a as u64, b as u64] {
        acc = acc.wrapping_add(lane.wrapping_mul(P2));
        acc = acc.rotate_left(31).wrapping_mul(P1);
    }
    acc = acc.wrapping_add(2 ^ (P5 ^ 3527539));
    if acc == u64::MAX {
        1546275796
    } else {
        acc
    }
}

const EMPTY: u8 = 255;
const SLOTS: usize = 512;

/// The table of a CPython set that only ever grows (Objects/setobject.c).
struct PySet {
    slots: [(u64, u8); SLOTS],
    mask: usize,
    used: usize,
}

impl PySet {
    fn new() -> PySet {
        PySet { slots: [(0, EMPTY); SLOTS], mask: 7, used: 0 }
    }

    fn free_slot(&self, hash: u64) -> usize {
        let mut perturb = hash;
        let mut i = hash as usize & self.mask;
        loop {
            let probes = if i + 9 <= self.mask { 9 } else { 0 };
            for j in i..=i + probes {
                if self.slots[j].1 == EMPTY {
                    return j;
                }
            }
            perturb >>= 5;
            i = i.wrapping_mul(5).wrapping_add(1).wrapping_add(perturb as usize) & self.mask;
        }
    }

    /// Adds an item that is not in the set yet.
    fn add(&mut self, hash: u64, item: u8) {
        let i = self.free_slot(hash);
        self.slots[i] = (hash, item);
        self.used += 1;
        if self.used * 5 >= self.mask * 3 {
            self.resize(self.used * 4);
        }
    }

    fn resize(&mut self, at_least: usize) {
        let mut size = 8;
        while size <= at_least {
            size <<= 1;
        }
        let old = self.slots;
        let old_mask = self.mask;
        self.slots = [(0, EMPTY); SLOTS];
        self.mask = size - 1;
        for &(hash, item) in &old[..=old_mask] {
            if item != EMPTY {
                let i = self.free_slot(hash);
                self.slots[i] = (hash, item);
            }
        }
    }

    fn items(&self) -> impl Iterator<Item = u8> + '_ {
        self.slots[..=self.mask].iter().filter(|s| s.1 != EMPTY).map(|s| s.1)
    }
}

impl State {
    /// The edges of ``edges`` in the order Board.buildable_edges lists them
    /// for a player with these road networks.
    pub fn python_edge_order(&self, seat: usize, out: &mut [u8; 72]) -> usize {
        // expandable_nodes = set().union(*components)
        let mut nodes = PySet::new();
        let mut seen = 0u64;
        for &component in self.players[seat].components.as_slice() {
            // the component's own set; what order it was built in is not kept
            let mut set = PySet::new();
            for n in bits(component as u128) {
                set.add(n as u64, n as u8);
            }
            // merging a set first makes room for all of it
            if (nodes.used + set.used) * 5 >= nodes.mask * 3 {
                nodes.resize((nodes.used + set.used) * 2);
            }
            for n in set.items() {
                if seen >> n & 1 == 0 {
                    nodes.add(n as u64, n);
                    seen |= 1 << n;
                }
            }
        }
        // {n for n in expandable_nodes if not is_enemy_node(n)}: a new set,
        // filled in the order of the union, so its own layout
        let enemies = self.enemy_nodes(seat);
        let mut own = PySet::new();
        for n in nodes.items() {
            if enemies >> n & 1 == 0 {
                own.add(n as u64, n);
            }
        }
        // for each of those nodes its edges, uncoloured ones into a set
        let mut edges = PySet::new();
        let mut taken = self.road_mask;
        for n in own.items() {
            for &(_, e) in &self.map.neighbors[n as usize] {
                if taken >> e & 1 == 0 {
                    taken |= 1 << e;
                    let (a, b) = self.map.edges[e as usize];
                    edges.add(pair_hash(a, b), e);
                }
            }
        }
        let mut count = 0;
        for e in edges.items() {
            out[count] = e;
            count += 1;
        }
        count
    }

    /// Reorders ``actions`` (as playable_actions lists them) the way the
    /// Python engine would. ``process`` stands for the random hash seed of a
    /// Python process.
    pub fn python_order(&self, actions: &mut [Action], process: u64) {
        let mut start = 0;
        while start < actions.len() {
            let kind = actions[start].kind;
            let mut end = start + 1;
            while end < actions.len() && actions[end].kind == kind {
                end += 1;
            }
            let run = &mut actions[start..end];
            if run.len() > 1 {
                match kind {
                    BUILD_ROAD => {
                        let mut order = [0u8; 72];
                        let count = self.python_edge_order(self.current_player, &mut order);
                        let mut rank = [0u8; 72];
                        for (i, &e) in order[..count].iter().enumerate() {
                            rank[e as usize] = i as u8;
                        }
                        run.sort_by_key(|a| {
                            let v = a.value();
                            rank[self.map.edge_index(v[0] as u8, v[1] as u8).expect("not an edge")]
                        });
                    }
                    MARITIME_TRADE | PLAY_YEAR_OF_PLENTY => run.sort_by_cached_key(|a| shuffled(process, a.value())),
                    // tiles keep their order, only the victims on one tile move
                    MOVE_ROBBER => run.sort_by_cached_key(|a| (a.value()[0], shuffled(process, &a.value()[1..]))),
                    _ => {}
                }
            }
            start = end;
        }
    }
}

/// A fixed random place for a value, different per ``process``.
fn shuffled(process: u64, value: &[i16]) -> u64 {
    value.iter().fold(process, |h, &v| {
        let mut z = (h ^ v as u16 as u64).wrapping_add(0x9e3779b97f4a7c15);
        z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
        z ^ (z >> 31)
    })
}
