//! Rust port of the parts of Catanatron that the review spends its time in.

mod board;
mod snapshot;
mod state;

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

use snapshot::Snapshot;
use state::State;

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
}

#[pymodule]
fn catan_rs(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<Game>()
}
