//! Rust port of the parts of Catanatron that the review spends its time in.

mod actions;
mod apply;
mod board;
mod chance;
mod dice;
mod pyorder;
mod sim;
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

    /// The moves in the order playouts see them (see pyorder.rs).
    #[pyo3(signature = (process=0))]
    fn actions_python_order(&self, process: u64) -> PyResult<Vec<Move>> {
        guard(|| {
            let mut out = Vec::new();
            self.state.playable_actions(&mut out);
            self.state.python_order(&mut out, process);
            out.iter().map(to_move).collect()
        })
    }

    fn winner(&self) -> Option<usize> {
        self.state.winner()
    }

    /// Balanced dice: the relative odds of totals 2-12 for ``seat``'s next roll.
    fn dice_weights(&self, seat: usize) -> PyResult<Vec<f64>> {
        match &self.state.dice {
            Some(d) if seat < self.state.num_players => Ok(d.weights(seat, self.state.num_players).to_vec()),
            _ => Err(PyValueError::new_err("no balanced dice, or no such seat")),
        }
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

/// A sampled world: (snapshot, moves to compare, seed).
type Job = (Snapshot, Vec<Move>, u64);

/// Tries every candidate of every world and plays the game out with the value
/// bot. Returns per world and candidate (winning seat or -1, moves played).
#[pyfunction]
#[pyo3(signature = (jobs, turn_cap, threads, eps=0.0, noise="uniform"))]
fn playouts(py: Python<'_>, jobs: Vec<Job>, turn_cap: i32, threads: usize, eps: f64, noise: &str) -> PyResult<Vec<Vec<(i32, u32)>>> {
    let mode = match noise {
        "uniform" => value::Noise::Uniform,
        "top3" => value::Noise::Top3,
        other => return Err(PyValueError::new_err(format!("unknown noise {other:?}, use \"uniform\" or \"top3\""))),
    };
    let mut worlds = Vec::with_capacity(jobs.len());
    for (snapshot, candidates, seed) in &jobs {
        let state = snapshot.to_state(None).map_err(PyValueError::new_err)?;
        let candidates = candidates.iter().map(|m| from_move(&state, m)).collect::<PyResult<_>>()?;
        worlds.push(sim::World { state, candidates, seed: *seed });
    }
    // other Python threads keep running meanwhile
    let results = py.detach(|| guard(|| sim::run(&worlds, turn_cap, threads, eps, mode)))?;
    Ok(results
        .iter()
        .map(|r| r.iter().map(|o| (o.winner.map_or(-1, |w| w as i32), o.moves)).collect())
        .collect())
}

#[pymodule]
fn catan_rs(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<Game>()?;
    m.add_function(wrap_pyfunction!(playouts, m)?)
}
