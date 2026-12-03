//! Rust port of the parts of Catanatron that the review spends its time in.

mod actions;
mod apply;
mod board;
mod chance;
mod snapshot;
mod state;
mod value;

use std::panic::{catch_unwind, AssertUnwindSafe};

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

use actions::Action;
use chance::Chance;
use snapshot::Snapshot;
use state::State;

/// A move as Python sees it: (seat, kind, value).
type Move = (u8, u8, Vec<i16>);

fn to_move(a: &Action) -> Move {
    (a.seat, a.kind, a.value().to_vec())
}

fn from_move(state: &State, m: &Move) -> PyResult<Action> {
    let (seat, kind, value) = m;
    if *seat as usize >= state.num_players || *kind > actions::END_TURN || value.len() > 11 {
        return Err(PyValueError::new_err("not an action"));
    }
    Ok(Action::new(*seat as usize, *kind, value))
}

/// The engine asserts what must hold; here that becomes a Python error.
fn guard<T>(f: impl FnOnce() -> T) -> PyResult<T> {
    catch_unwind(AssertUnwindSafe(f)).map_err(|e| {
        let text = e
            .downcast_ref::<&str>()
            .map(|s| s.to_string())
            .or_else(|| e.downcast_ref::<String>().cloned())
            .unwrap_or_default();
        PyValueError::new_err(format!("Rust engine: {text}"))
    })
}

fn chance(tape: Option<Vec<u32>>, seed: u64) -> Chance {
    match tape {
        Some(t) => Chance::Tape(t.into_iter().map(|x| x as u8).collect()),
        None => Chance::seeded(seed),
    }
}

fn used_up(chance: &Chance) -> PyResult<()> {
    match chance {
        Chance::Tape(t) if !t.is_empty() => Err(PyValueError::new_err("recorded chance outcomes left over")),
        _ => Ok(()),
    }
}

#[pyclass]
struct Game {
    state: State,
}

#[pymethods]
impl Game {
    #[new]
    fn new(snapshot: Snapshot) -> PyResult<Game> {
        Ok(Game { state: snapshot.to_state(None).map_err(PyValueError::new_err)? })
    }

    fn snapshot(&self) -> Snapshot {
        Snapshot::from_state(&self.state)
    }

    fn actions(&self) -> PyResult<Vec<Move>> {
        guard(|| {
            let mut out = Vec::new();
            self.state.playable_actions(&mut out);
            out.iter().map(to_move).collect()
        })
    }

    /// Plays a move. ``result``: what a log says chance decided. ``tape``:
    /// recorded chance outcomes, all of which must get used.
    #[pyo3(signature = (action, result=None, tape=None, seed=0))]
    fn execute(&mut self, action: Move, result: Option<Vec<i16>>, tape: Option<Vec<u32>>, seed: u64) -> PyResult<()> {
        let action = from_move(&self.state, &action)?;
        let mut chance = chance(tape, seed);
        let state = &mut self.state;
        guard(|| state.apply(&action, result.as_deref(), &mut chance))?;
        used_up(&chance)
    }

    fn winner(&self) -> Option<usize> {
        self.state.winner()
    }

    /// The value function for the player in ``seat``.
    fn value(&self, seat: usize) -> PyResult<f64> {
        if seat >= self.state.num_players {
            return Err(PyValueError::new_err("no such seat"));
        }
        guard(|| self.state.value(seat))
    }

    /// The value bot's move for the player to move.
    #[pyo3(signature = (tape=None, seed=0))]
    fn decide(&self, tape: Option<Vec<u32>>, seed: u64) -> PyResult<Move> {
        let mut chance = chance(tape, seed);
        let action = guard(|| {
            let mut actions = Vec::new();
            self.state.playable_actions(&mut actions);
            assert!(!actions.is_empty(), "no moves");
            self.state.decide(&actions, &mut chance)
        })?;
        used_up(&chance)?;
        Ok(to_move(&action))
    }
}

#[pymodule]
fn catan_rs(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<Game>()
}
