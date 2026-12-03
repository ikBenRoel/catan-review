//! The part of a game that never changes: the map and the board graph.
//! Land has 54 nodes and 72 edges, so sets of them are bit masks. Edges are
//! numbered in (low node, high node) order, which is the move order of
//! review/reference/canonical.py.

pub const NODES: usize = 54;
pub const EDGES: usize = 72;

/// Bit positions of the set bits, lowest first.
pub fn bits(mut mask: u128) -> impl Iterator<Item = usize> {
    std::iter::from_fn(move || {
        if mask == 0 {
            return None;
        }
        let i = mask.trailing_zeros() as usize;
        mask &= mask - 1;
        Some(i)
    })
}

/// Python's sum() of floats (Neumaier compensation, CPython 3.12 and later).
pub fn py_sum(values: impl IntoIterator<Item = f64>) -> f64 {
    let (mut total, mut comp) = (0.0f64, 0.0f64);
    for x in values {
        let t = total + x;
        if total.abs() >= x.abs() {
            comp += (total - t) + x;
        } else {
            comp += (x - t) + total;
        }
        total = t;
    }
    if comp != 0.0 && comp.is_finite() {
        total + comp
    } else {
        total
    }
}

#[derive(Clone)]
pub struct Tile {
    /// Resource index, or -1 for the desert.
    pub resource: i8,
    pub number: i8,
    pub proba: f64,
    pub nodes: Vec<u8>,
}

#[derive(Clone)]
pub struct Map {
    pub edges: [(u8, u8); EDGES],
    /// Edges touching each node.
    pub node_edges: [u128; NODES],
    /// Neighbouring nodes with the edge leading there.
    pub neighbors: Vec<Vec<(u8, u8)>>,
    pub neighbor_mask: [u64; NODES],
    pub tiles: Vec<Tile>,
    pub node_tiles: Vec<Vec<u8>>,
    /// (resource or -1 for any, nodes of that port)
    pub ports: Vec<(i8, u64)>,
    /// What a node yields per resource, with no robber.
    pub node_production: [[f64; 5]; NODES],
    /// The same, summed the way Python's sum() does it.
    pub node_effective: [[f64; 5]; NODES],
}

impl Map {
    pub fn new(edges: &[(u8, u8)], order: &[Vec<u32>], tiles: Vec<Tile>, ports: Vec<(i8, u64)>) -> Result<Map, String> {
        let edges: [(u8, u8); EDGES] = edges.try_into().map_err(|_| "expected 72 land edges".to_string())?;
        let mut node_edges = [0u128; NODES];
        let mut neighbors = vec![Vec::new(); NODES];
        let mut neighbor_mask = [0u64; NODES];
        for (i, &(a, b)) in edges.iter().enumerate() {
            if a as usize >= NODES || b as usize >= NODES || a >= b {
                return Err("bad edge".into());
            }
            for (x, y) in [(a, b), (b, a)] {
                node_edges[x as usize] |= 1 << i;
                neighbor_mask[x as usize] |= 1 << y;
            }
        }
        if order.len() != NODES {
            return Err("expected neighbours of 54 nodes".into());
        }
        for (x, list) in order.iter().enumerate() {
            for &y in list {
                let key = ((x as u32).min(y) as u8, (x as u32).max(y) as u8);
                let i = edges.iter().position(|&e| e == key).ok_or("neighbour without an edge")?;
                neighbors[x].push((y as u8, i as u8));
            }
        }
        let mut node_tiles = vec![Vec::new(); NODES];
        for (i, t) in tiles.iter().enumerate() {
            for &n in &t.nodes {
                node_tiles[n as usize].push(i as u8);
            }
        }
        let mut map = Map {
            edges,
            node_edges,
            neighbors,
            neighbor_mask,
            tiles,
            node_tiles,
            ports,
            node_production: [[0.0; 5]; NODES],
            node_effective: [[0.0; 5]; NODES],
        };
        for n in 0..NODES {
            for r in 0..5 {
                let mut naive = 0.0;
                for &t in &map.node_tiles[n] {
                    if map.tiles[t as usize].resource == r as i8 {
                        naive += map.tiles[t as usize].proba;
                    }
                }
                map.node_production[n][r] = naive;
                map.node_effective[n][r] = map.production_without(n, r, usize::MAX);
            }
        }
        Ok(map)
    }

    /// Yield of a node for one resource with the robber on tile ``robber``.
    pub fn production_without(&self, node: usize, resource: usize, robber: usize) -> f64 {
        py_sum(self.node_tiles[node].iter().filter_map(|&t| {
            let tile = &self.tiles[t as usize];
            (tile.resource == resource as i8 && t as usize != robber).then_some(tile.proba)
        }))
    }

    pub fn edge_index(&self, a: u8, b: u8) -> Option<usize> {
        let key = (a.min(b), a.max(b));
        self.edges.iter().position(|&e| e == key)
    }
}
