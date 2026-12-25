//! Mapping expressions for show files, on top of `evalexpr`.
//!
//! Expressions are compiled once at show load. They can use numbers,
//! arithmetic, comparisons, `&&`/`||`, `if(cond, a, b)`, `min`, `max`,
//! `floor`, `round`, `ceil`, `abs` (`math::abs`) and Lux's `clamp(x)` /
//! `clamp(x, lo, hi)` (default 0–255). Names: see [`VARIABLES`]. Evaluation
//! uses a read-only context, so expressions can't assign or keep state.

use evalexpr::{
    ContextWithMutableFunctions, ContextWithMutableVariables, DefaultNumericTypes, EvalexprError,
    Function, HashMapContext, Node, Value as EV,
};

use crate::bus::Event;
use crate::value::Value;

/// Names available to expressions.
pub const VARIABLES: &[&str] = &[
    "value", "velocity", "note", "last", "n", "a0", "a1", "a2", "a3", "a4", "a5", "a6", "a7",
];

#[derive(Debug, thiserror::Error)]
#[error("expression {src:?}: {msg}")]
pub struct ExprError {
    pub src: String,
    pub msg: String,
}

#[derive(Debug, Clone)]
pub struct Expr {
    src: String,
    node: Node<DefaultNumericTypes>,
}

impl Expr {
    pub fn compile(src: &str) -> Result<Self, ExprError> {
        let err = |msg: String| ExprError {
            src: src.to_owned(),
            msg,
        };
        let node = evalexpr::build_operator_tree::<DefaultNumericTypes>(src)
            .map_err(|e| err(e.to_string()))?;
        if let Some(bad) = node
            .iter_variable_identifiers()
            .find(|v| !VARIABLES.contains(v))
        {
            return Err(err(format!(
                "unknown name {bad:?} (available: {})",
                VARIABLES.join(", ")
            )));
        }
        Ok(Self {
            src: src.to_owned(),
            node,
        })
    }

    pub fn src(&self) -> &str {
        &self.src
    }

    pub fn eval(&self, ctx: &HashMapContext) -> Result<Value, ExprError> {
        let v = self.node.eval_with_context(ctx).map_err(|e| ExprError {
            src: self.src.clone(),
            msg: e.to_string(),
        })?;
        Ok(match v {
            EV::Int(i) => Value::Int(i),
            EV::Float(f) => Value::Float(f),
            EV::Boolean(b) => Value::Bool(b),
            EV::String(s) => Value::Str(s),
            other => {
                return Err(ExprError {
                    src: self.src.clone(),
                    msg: format!("unsupported result {other:?}"),
                });
            }
        })
    }

    pub fn eval_bool(&self, ctx: &HashMapContext) -> Result<bool, ExprError> {
        Ok(match self.eval(ctx)? {
            Value::Bool(b) => b,
            v => v.as_f64().is_some_and(|x| x != 0.0),
        })
    }
}

fn to_ev(v: &Value) -> EV {
    match v {
        Value::Int(i) => EV::Int(*i),
        Value::Float(f) => EV::Float(*f),
        Value::Bool(b) => EV::Boolean(*b),
        Value::Str(s) => EV::String(s.clone()),
    }
}

fn clamp_fn() -> Function<DefaultNumericTypes> {
    Function::new(|arg: &EV| {
        let (x, lo, hi): (f64, f64, f64) = match arg {
            EV::Tuple(t) if t.len() == 3 => {
                (t[0].as_number()?, t[1].as_number()?, t[2].as_number()?)
            }
            EV::Tuple(_) => {
                return Err(EvalexprError::CustomMessage(
                    "clamp takes 1 or 3 arguments".into(),
                ));
            }
            v => (v.as_number()?, 0.0, 255.0),
        };
        let r = x.max(lo).min(hi);
        Ok(if matches!(arg, EV::Int(_)) {
            EV::Int(r as i64)
        } else {
            EV::Float(r)
        })
    })
}

/// Build the expression context for an incoming event.
pub fn context_for(ev: &Event) -> HashMapContext {
    let mut ctx = HashMapContext::new();
    let set = |ctx: &mut HashMapContext, k: &str, v: EV| {
        ctx.set_value(k.to_owned(), v).expect("context is mutable");
    };
    let last = ev.last_part().parse::<i64>().unwrap_or(0);
    set(&mut ctx, "last", EV::Int(last));
    set(&mut ctx, "note", EV::Int(last));
    set(&mut ctx, "n", EV::Int(ev.args.len() as i64));
    let first = ev.args.first().map_or(EV::Int(0), to_ev);
    set(&mut ctx, "value", first.clone());
    set(&mut ctx, "velocity", first);
    for i in 0..8 {
        let v = ev.args.get(i).map_or(EV::Int(0), to_ev);
        set(&mut ctx, &format!("a{i}"), v);
    }
    ctx.set_function("clamp".into(), clamp_fn())
        .expect("context is mutable");
    ctx.set_function(
        "abs".into(),
        Function::new(|a: &EV| {
            let x: f64 = a.as_number()?;
            Ok(EV::Float(x.abs()))
        }),
    )
    .expect("context is mutable");
    ctx
}

#[cfg(test)]
mod tests {
    use super::*;

    fn eval(src: &str, ev: &Event) -> Value {
        Expr::compile(src).unwrap().eval(&context_for(ev)).unwrap()
    }

    #[test]
    fn evaluates_against_event() {
        let ev = Event::new("/midi/in/pads/note/36", vec![100.into(), 1.into()]);
        assert_eq!(eval("velocity * 2", &ev), Value::Int(200));
        assert_eq!(eval("clamp(velocity * 3)", &ev), Value::Int(255));
        assert_eq!(eval("clamp(velocity, 0, 50)", &ev), Value::Float(50.0));
        assert_eq!(eval("note", &ev), Value::Int(36));
        assert_eq!(eval("if(a1 == 1, 10, 20)", &ev), Value::Int(10));
        assert_eq!(eval("a0 >= 10 && a0 < 200", &ev), Value::Bool(true));
        assert_eq!(eval("min(1, 2) + abs(-3)", &ev), Value::Float(4.0));
    }

    #[test]
    fn rejects_unknown_names_and_bad_syntax() {
        assert!(
            Expr::compile("nope + 1")
                .unwrap_err()
                .msg
                .contains("unknown name")
        );
        assert!(Expr::compile("(1 + 2").is_err());
    }

    #[test]
    fn cannot_assign() {
        let e = Expr::compile("value = 3").unwrap();
        let ev = Event::new("/x", vec![1.into()]);
        assert!(e.eval(&context_for(&ev)).is_err());
    }
}
