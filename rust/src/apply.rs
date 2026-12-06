//! Carrying out a move (Catanatron's apply_action.py, state_functions.py and
//! models/board.py), including its quirks: the goal is the same behaviour.

use crate::actions::*;
use crate::board::bits;
use crate::chance::Chance;
use crate::state::*;

impl State {
    /// Applies ``action``. ``result`` is what a game log says chance decided
    /// (dice, drawn card, stolen card); without it ``chance`` decides.
    pub fn apply(&mut self, action: &Action, result: Option<&[i16]>, chance: &mut Chance) {
        let c = action.seat as usize;
        let v = action.value();
        match action.kind {
            END_TURN => {
                self.clean_turn(c);
                self.advance_turn(1);
                self.prompt = Prompt::PlayTurn;
            }
            BUILD_SETTLEMENT => self.apply_settlement(c, v[0] as usize),
            BUILD_ROAD => {
                let edge = self.map.edge_index(v[0] as u8, v[1] as u8).expect("not an edge");
                self.apply_road(c, edge);
            }
            BUILD_CITY => {
                let n = v[0] as usize;
                assert!(self.building[n] == c as u8 && self.city_mask >> n & 1 == 0, "no settlement there");
                self.city_mask |= 1 << n;
                let p = &mut self.players[c];
                let i = p.settlements.as_slice().iter().position(|&x| x as usize == n).unwrap();
                p.settlements.remove(i);
                p.cities.push(n as u8);
                p.settlements_available += 1;
                p.cities_available -= 1;
                p.vps += 1;
                p.actual_vps += 1;
                // as in Catanatron, the bank gets the city's cost
                self.pay(c, &CITY_COST);
            }
            BUY_DEV => {
                assert!(self.deck.len() > 0, "no more development cards");
                assert!(self.players[c].holds(&DEV_COST), "no money for a development card");
                let card = match result {
                    Some(r) if *self.deck.as_slice().last().unwrap() as i16 != r[0] => {
                        let i = self.deck.as_slice().iter().position(|&d| d as i16 == r[0]).expect("card not in deck");
                        self.deck.remove(i)
                    }
                    _ => self.deck.pop().unwrap(),
                } as usize;
                let p = &mut self.players[c];
                p.devs[card] += 1;
                if card == VICTORY_POINT {
                    p.actual_vps += 1;
                }
                self.pay(c, &DEV_COST);
            }
            ROLL => {
                self.players[c].has_rolled = true;
                let players = self.num_players;
                let (a, b) = match (result, &mut self.dice) {
                    (Some(r), dice) => {
                        if let Some(d) = dice {
                            d.record(c, r[0], r[1]);
                        }
                        (r[0], r[1])
                    }
                    (None, Some(d)) => d.throw(c, players, chance),
                    (None, None) => (chance.die() as i16, chance.die() as i16),
                };
                self.apply_roll((a + b) as i8);
            }
            DISCARD => {
                assert!(self.discard_counts[c] > 0, "nothing to discard");
                let r = v[0] as usize;
                assert!(self.players[c].hand[r] >= 1, "card not in hand");
                self.players[c].hand[r] -= 1;
                self.bank[r] += 1;
                self.discard_counts[c] -= 1;
                if self.discard_counts[c] == 0 {
                    let next = (self.current_player + 1..self.num_players).find(|&i| self.discard_counts[i] > 0);
                    match next {
                        Some(i) => self.current_player = i,
                        None => {
                            self.current_player = self.current_turn;
                            self.prompt = Prompt::MoveRobber;
                            self.discarding = false;
                            self.moving_knight = true;
                            self.discard_counts = [0; MAX_PLAYERS];
                        }
                    }
                }
            }
            MOVE_ROBBER => {
                if v[1] >= 0 {
                    let victim = v[1] as usize;
                    let r = match result {
                        Some(r) => r[0] as usize,
                        None => chance.steal(&self.players[victim].hand),
                    };
                    assert!(self.players[victim].hand[r] >= 1, "nothing to steal");
                    self.players[victim].hand[r] -= 1;
                    self.players[c].hand[r] += 1;
                }
                self.robber = v[0] as u8;
                self.prompt = Prompt::PlayTurn;
            }
            PLAY_KNIGHT => {
                // who held the largest army before this card counts
                let holder = (0..self.num_players)
                    .find(|&i| self.players[i].has_army)
                    .map(|i| (i, self.players[i].played[KNIGHT]));
                self.play_dev(c, KNIGHT);
                let size = self.players[c].played[KNIGHT];
                if size >= 3 {
                    match holder {
                        None => self.award_army(c),
                        Some((other, n)) if n < size && other != c => {
                            self.award_army(c);
                            let p = &mut self.players[other];
                            p.has_army = false;
                            p.vps -= 2;
                            p.actual_vps -= 2;
                        }
                        _ => {}
                    }
                }
                self.prompt = Prompt::MoveRobber;
            }
            PLAY_YEAR_OF_PLENTY => {
                for &r in v {
                    let r = r as usize;
                    assert!(self.bank[r] >= 1, "bank is out of this card");
                    self.bank[r] -= 1;
                    self.players[c].hand[r] += 1;
                }
                self.play_dev(c, YEAR_OF_PLENTY);
                self.prompt = Prompt::PlayTurn;
            }
            PLAY_MONOPOLY => {
                let r = v[0] as usize;
                for other in (0..self.num_players).filter(|&o| o != c) {
                    let n = self.players[other].hand[r];
                    self.players[other].hand[r] = 0;
                    self.players[c].hand[r] += n;
                }
                self.play_dev(c, MONOPOLY);
                self.prompt = Prompt::PlayTurn;
            }
            PLAY_ROAD_BUILDING => {
                self.play_dev(c, ROAD_BUILDING);
                self.road_building = true;
                self.free_roads = 2;
                self.prompt = Prompt::PlayTurn;
            }
            MARITIME_TRADE => {
                let mut offer = [0i16; 5];
                v[..4].iter().filter(|&&r| r >= 0).for_each(|&r| offer[r as usize] += 1);
                let get = v[4] as usize;
                assert!(self.players[c].holds(&offer), "trading without the cards");
                assert!(self.bank[get] >= 1, "bank is out of this card");
                self.pay(c, &offer);
                self.players[c].hand[get] += 1;
                self.bank[get] -= 1;
                self.prompt = Prompt::PlayTurn;
            }
            OFFER_TRADE => {
                self.resolving_trade = true;
                self.trade[..10].copy_from_slice(&v[..10]);
                self.trade[10] = self.current_turn as i16;
                self.current_player = (0..self.num_players).find(|&i| i != c).unwrap();
                self.prompt = Prompt::DecideTrade;
            }
            ACCEPT_TRADE => {
                self.acceptees[c] = true;
                match self.next_to_answer(c) {
                    Some(i) => self.current_player = i,
                    None => {
                        self.current_player = self.current_turn;
                        self.prompt = Prompt::DecideAcceptees;
                    }
                }
            }
            REJECT_TRADE => match self.next_to_answer(c) {
                Some(i) => self.current_player = i,
                None => {
                    if !self.acceptees.contains(&true) {
                        self.reset_trade();
                        self.prompt = Prompt::PlayTurn;
                    } else {
                        self.prompt = Prompt::DecideAcceptees;
                    }
                    self.current_player = self.current_turn;
                }
            },
            CONFIRM_TRADE => {
                let other = v[10] as usize;
                for r in 0..5 {
                    let (give, get) = (v[r], v[5 + r]);
                    self.players[c].hand[r] += get - give;
                    self.players[other].hand[r] += give - get;
                }
                self.reset_trade();
                self.current_player = self.current_turn;
                self.prompt = Prompt::PlayTurn;
            }
            CANCEL_TRADE => {
                self.reset_trade();
                self.current_player = self.current_turn;
                self.prompt = Prompt::PlayTurn;
            }
            _ => panic!("unknown action"),
        }
    }

    /// Moves cards from a hand to the bank.
    fn pay(&mut self, seat: usize, cost: &[i16; 5]) {
        for r in 0..5 {
            self.players[seat].hand[r] -= cost[r];
            self.bank[r] += cost[r];
        }
    }

    fn advance_turn(&mut self, direction: i32) {
        let n = self.num_players as i32;
        let next = (self.current_player as i32 + direction).rem_euclid(n) as usize;
        self.current_player = next;
        self.current_turn = next;
        self.num_turns += 1;
    }

    fn clean_turn(&mut self, seat: usize) {
        let p = &mut self.players[seat];
        p.played_dev_in_turn = false;
        p.has_rolled = false;
        for card in 0..4 {
            p.owned_at_start[card] = p.devs[card] > 0;
        }
    }

    fn next_to_answer(&self, seat: usize) -> Option<usize> {
        (self.current_player + 1..self.num_players).find(|&i| i != seat)
    }

    fn reset_trade(&mut self) {
        self.resolving_trade = false;
        self.trade = [0; 11];
        self.acceptees = [false; MAX_PLAYERS];
    }

    fn play_dev(&mut self, seat: usize, card: usize) {
        let p = &mut self.players[seat];
        assert!(p.can_play(card), "cannot play this card now");
        p.devs[card] -= 1;
        p.played_dev_in_turn = true;
        p.played[card] += 1;
    }

    fn award_army(&mut self, seat: usize) {
        let p = &mut self.players[seat];
        p.has_army = true;
        p.vps += 2;
        p.actual_vps += 2;
    }

    fn apply_roll(&mut self, number: i8) {
        if number == 7 {
            let mut counts = [0i16; MAX_PLAYERS];
            for i in 0..self.num_players {
                let cards = self.players[i].num_cards();
                if cards > self.discard_limit {
                    counts[i] = cards / 2;
                }
            }
            self.discard_counts = counts;
            match (0..self.num_players).find(|&i| counts[i] > 0) {
                Some(i) => {
                    self.current_player = i;
                    self.prompt = Prompt::Discard;
                    self.discarding = true;
                }
                None => {
                    self.prompt = Prompt::MoveRobber;
                    self.moving_knight = true;
                }
            }
            return;
        }
        let mut payout = [[0i16; 5]; MAX_PLAYERS];
        for (t, tile) in self.map.tiles.iter().enumerate() {
            if tile.number != number || t == self.robber as usize {
                continue;
            }
            for &n in &tile.nodes {
                let owner = self.building[n as usize];
                if owner != NONE {
                    payout[owner as usize][tile.resource as usize] += 1 + (self.city_mask >> n & 1) as i16;
                }
            }
        }
        // a resource the bank can't pay in full goes to nobody
        for r in 0..5 {
            let total: i16 = payout.iter().map(|p| p[r]).sum();
            if total <= self.bank[r] {
                for i in 0..self.num_players {
                    self.players[i].hand[r] += payout[i][r];
                }
                self.bank[r] -= total;
            }
        }
        self.prompt = Prompt::PlayTurn;
    }

    fn apply_settlement(&mut self, seat: usize, node: usize) {
        assert!(self.building[node] == NONE, "a building exists there");
        let initial = self.initial_phase;
        let allowed = if initial { self.buildable } else { self.buildable & self.players[seat].network() };
        assert!(allowed >> node & 1 == 1, "no settlement allowed there");
        self.building[node] = seat as u8;
        self.built |= 1 << node;

        let previous = self.road_color;
        if initial {
            self.players[seat].components.push(1 << node);
        } else {
            self.cut_roads(seat, node);
        }
        self.buildable &= !(1 << node | self.map.neighbor_mask[node]);

        let p = &mut self.players[seat];
        p.settlements.push(node as u8);
        p.settlements_available -= 1;
        p.vps += 1;
        p.actual_vps += 1;

        if initial {
            // the second settlement yields its surroundings
            if p.settlements.len() == 2 {
                for &t in &self.map.node_tiles[node] {
                    let r = self.map.tiles[t as usize].resource;
                    if r >= 0 {
                        self.bank[r as usize] -= 1;
                        self.players[seat].hand[r as usize] += 1;
                    }
                }
            }
            self.prompt = Prompt::InitialRoad;
        } else {
            self.pay(seat, &SETTLEMENT_COST);
            self.maintain_longest_road(previous);
        }
    }

    /// A new settlement on ``node`` blocks or splits other players' roads.
    fn cut_roads(&mut self, builder: usize, node: usize) {
        for other in (0..self.num_players).filter(|&o| o != builder) {
            let roads = self.players[other].roads;
            let mut ends = [0usize; 3];
            let mut count = 0;
            for &(next, edge) in &self.map.neighbors[node] {
                if roads >> edge & 1 == 1 {
                    ends[count] = next as usize;
                    count += 1;
                }
            }
            if count == 2 {
                // plowed: the two sides become networks of their own
                let a = self.walk(ends[0], other);
                let c = self.walk(ends[1], other);
                let i = self.component_of(other, node).expect("road without a network");
                self.players[other].components.remove(i);
                self.players[other].components.push(a);
                self.players[other].components.push(c);
                let longest = self.players[other]
                    .components
                    .as_slice()
                    .iter()
                    .map(|&set| self.longest_path(set, other))
                    .max()
                    .unwrap();
                *self.road_length_entry(other) = longest;
                // As in Catanatron's longest_road_after_cut (printed rules): the
                // holder keeps it at 5 or more if no road is longer; else the one
                // longest road of 5 or more takes it; else nobody holds it.
                let entries = self.road_lengths.as_slice();
                let longest = entries.iter().map(|e| e.1).max().unwrap_or(0);
                let held = entries.iter().find(|e| e.0 == self.road_color).map(|e| e.1);
                match held {
                    Some(len) if len >= 5 && len >= longest => self.road_length = len,
                    _ => {
                        let mut leaders = entries.iter().filter(|e| e.1 == longest);
                        let first = leaders.next().map(|e| e.0);
                        let tied = leaders.next().is_some();
                        self.road_color = match first {
                            Some(seat) if longest >= 5 && !tied => seat,
                            _ => NONE,
                        };
                        self.road_length = longest;
                    }
                }
            } else if count == 1 {
                if let Some(i) = self.component_of(other, node) {
                    self.players[other].components.as_mut_slice()[i] &= !(1 << node);
                }
            }
        }
    }

    /// Nodes reached from ``start`` over the player's roads; enemy buildings
    /// are reached but not passed.
    fn walk(&self, start: usize, seat: usize) -> u64 {
        let roads = self.players[seat].roads;
        let enemies = self.enemy_nodes(seat);
        let mut visited = 0u64;
        let mut agenda = vec![start];
        while let Some(n) = agenda.pop() {
            visited |= 1 << n;
            if enemies >> n & 1 == 1 {
                continue;
            }
            for &(next, edge) in &self.map.neighbors[n] {
                if visited >> next & 1 == 0 && roads >> edge & 1 == 1 {
                    agenda.push(next as usize);
                }
            }
        }
        visited
    }

    fn component_of(&self, seat: usize, node: usize) -> Option<usize> {
        self.players[seat].components.as_slice().iter().position(|&c| c >> node & 1 == 1)
    }

    /// Longest trail over the player's roads starting in ``nodes``. A road
    /// counts up to an enemy building but doesn't go past it.
    fn longest_path(&self, nodes: u64, seat: usize) -> i16 {
        fn trail(s: &State, node: usize, roads: u128, enemies: u64) -> i16 {
            let mut best = 0;
            for &(next, edge) in &s.map.neighbors[node] {
                if roads >> edge & 1 == 1 {
                    let further = if enemies >> next & 1 == 1 {
                        0
                    } else {
                        trail(s, next as usize, roads & !(1 << edge), enemies)
                    };
                    best = best.max(1 + further);
                }
            }
            best
        }
        let all_roads = self.players[seat].roads;
        let enemies = self.enemy_nodes(seat);
        // Only this component's roads; a road may end at an enemy building on
        // both sides: start there too.
        let mut roads = 0u128;
        let mut starts = nodes;
        for n in bits(nodes as u128) {
            for &(next, edge) in &self.map.neighbors[n] {
                if all_roads >> edge & 1 == 1 {
                    roads |= 1 << edge;
                    if enemies >> next & 1 == 1 {
                        starts |= 1 << next;
                    }
                }
            }
        }
        bits(starts as u128).map(|n| trail(self, n, roads, enemies)).max().unwrap_or(0)
    }

    fn road_length_entry(&mut self, seat: usize) -> &mut i16 {
        let i = match self.road_lengths.as_slice().iter().position(|e| e.0 as usize == seat) {
            Some(i) => i,
            None => {
                self.road_lengths.push((seat as u8, 0));
                self.road_lengths.len() - 1
            }
        };
        &mut self.road_lengths.as_mut_slice()[i].1
    }

    /// Board side of a new road; returns who held the longest road before.
    fn place_road(&mut self, seat: usize, edge: usize) -> u8 {
        assert!(self.buildable_edges(seat) >> edge & 1 == 1, "no road allowed there");
        self.players[seat].roads |= 1 << edge;
        self.road_mask |= 1 << edge;

        let (a, b) = self.map.edges[edge];
        let (a, b) = (a as usize, b as usize);
        let enemies = self.enemy_nodes(seat);
        let (ia, ib) = (self.component_of(seat, a), self.component_of(seat, b));
        let i = if ia.is_none() && enemies >> a & 1 == 0 {
            let i = ib.expect("road not connected");
            self.players[seat].components.as_mut_slice()[i] |= 1 << a;
            i
        } else if ib.is_none() && enemies >> b & 1 == 0 {
            let i = ia.expect("road not connected");
            self.players[seat].components.as_mut_slice()[i] |= 1 << b;
            i
        } else {
            match (ia, ib) {
                (Some(x), Some(y)) if x != y => {
                    // the network of the lower node keeps its place
                    let comps = &mut self.players[seat].components;
                    let merged = comps.as_slice()[x] | comps.as_slice()[y];
                    comps.as_mut_slice()[x] = merged;
                    comps.remove(y);
                    if y < x {
                        x - 1
                    } else {
                        x
                    }
                }
                _ => ia.or(ib).expect("road not connected"),
            }
        };
        let candidate = self.longest_path(self.players[seat].components.as_slice()[i], seat);
        let previous = self.road_color;
        let entry = self.road_length_entry(seat);
        *entry = (*entry).max(candidate);
        if candidate >= 5 && candidate > self.road_length {
            self.road_color = seat as u8;
            self.road_length = candidate;
        }
        previous
    }

    fn maintain_longest_road(&mut self, previous: u8) {
        for &(seat, length) in self.road_lengths.as_slice() {
            self.players[seat as usize].longest_road_length = length;
        }
        let holder = self.road_color;
        if holder == previous {
            return;
        }
        // After a cut nobody may hold it (see cut_roads).
        if holder != NONE {
            let p = &mut self.players[holder as usize];
            p.has_road = true;
            p.vps += 2;
            p.actual_vps += 2;
        }
        if previous != NONE {
            let p = &mut self.players[previous as usize];
            p.has_road = false;
            p.vps -= 2;
            p.actual_vps -= 2;
        }
    }

    fn apply_road(&mut self, seat: usize, edge: usize) {
        let previous = self.place_road(seat, edge);
        let free = self.initial_phase || (self.road_building && self.free_roads > 0);
        self.players[seat].roads_available -= 1;
        if !free {
            self.pay(seat, &ROAD_COST);
        }
        if self.initial_phase {
            let placed: usize = self.players[..self.num_players].iter().map(|p| p.settlements.len()).sum();
            let n = self.num_players;
            if placed < n {
                self.advance_turn(1);
                self.prompt = Prompt::InitialSettlement;
            } else if placed == n {
                self.prompt = Prompt::InitialSettlement;
            } else if placed == 2 * n {
                self.initial_phase = false;
                self.prompt = Prompt::PlayTurn;
            } else {
                self.advance_turn(-1);
                self.prompt = Prompt::InitialSettlement;
            }
        } else {
            self.maintain_longest_road(previous);
            if free {
                self.free_roads -= 1;
                if self.free_roads == 0 || !self.has_road_move(seat) {
                    self.road_building = false;
                    self.free_roads = 0;
                }
            }
        }
    }
}
