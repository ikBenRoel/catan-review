//! Playing sampled worlds to the end, spread over threads.

use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;

use crate::actions::Action;
use crate::chance::Chance;
use crate::state::State;
use crate::value::Noise;

/// One sampled world and the moves to compare in it.
pub struct World {
    pub state: State,
    pub candidates: Vec<Action>,
    pub seed: u64,
}

#[derive(Clone, Copy)]
pub struct Outcome {
    /// Winning seat, if the game ended within the turn limit.
    pub winner: Option<usize>,
    pub moves: u32,
}

/// The value bot plays every seat until someone wins or ``turn_cap`` turns
/// have passed.
fn playout(state: &mut State, chance: &mut Chance, turn_cap: i32, process: u64, actions: &mut Vec<Action>, eps: f64, mode: Noise) -> Outcome {
    let limit = state.num_turns + turn_cap;
    let mut moves = 0;
    loop {
        let winner = state.winner();
        if winner.is_some() || state.num_turns >= limit {
            return Outcome { winner, moves };
        }
        state.playable_actions(actions);
        assert!(!actions.is_empty(), "no moves");
        state.python_order(actions, process);
        let action = state.decide_noisy(actions, chance, eps, mode);
        state.apply(&action, None, chance);
        moves += 1;
    }
}

/// Plays ``candidate`` in the world and the game out from there. Every
/// candidate of a world starts from the same random stream, so differences
/// come from the move more than from luck.
fn try_candidate(world: &World, candidate: &Action, turn_cap: i32, actions: &mut Vec<Action>, eps: f64, mode: Noise) -> Outcome {
    let mut state = world.state.clone();
    // a map of its own: copies count references, which threads would fight over
    state.map = Arc::new((*world.state.map).clone());
    let mut chance = Chance::seeded(world.seed);
    state.apply(candidate, None, &mut chance);
    playout(&mut state, &mut chance, turn_cap, world.seed, actions, eps, mode)
}

/// ``result[w][c]``: candidate ``c`` of world ``w``.
pub fn run(worlds: &[World], turn_cap: i32, threads: usize, eps: f64, mode: Noise) -> Vec<Vec<Outcome>> {
    let tasks: Vec<(usize, usize)> = worlds
        .iter()
        .enumerate()
        .flat_map(|(w, world)| (0..world.candidates.len()).map(move |c| (w, c)))
        .collect();
    let next = AtomicUsize::new(0);
    let work = || {
        let mut done = Vec::new();
        let mut actions = Vec::new();
        while let Some(&(w, c)) = tasks.get(next.fetch_add(1, Ordering::Relaxed)) {
            let world = &worlds[w];
            done.push((w, c, try_candidate(world, &world.candidates[c], turn_cap, &mut actions, eps, mode)));
        }
        done
    };
    let mut result: Vec<Vec<Outcome>> = worlds
        .iter()
        .map(|w| vec![Outcome { winner: None, moves: 0 }; w.candidates.len()])
        .collect();
    std::thread::scope(|scope| {
        let workers: Vec<_> = (0..threads.clamp(1, tasks.len().max(1))).map(|_| scope.spawn(work)).collect();
        for worker in workers {
            match worker.join() {
                Ok(done) => done.into_iter().for_each(|(w, c, outcome)| result[w][c] = outcome),
                Err(panic) => std::panic::resume_unwind(panic),
            }
        }
    });
    result
}
