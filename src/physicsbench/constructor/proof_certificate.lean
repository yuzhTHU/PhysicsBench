-- Included after the trusted challenge. The exchange format contains kernel terms only.
namespace PhysicsBenchCertificate
open Lean

inductive Part where
  | text (s : String) | number (i : Nat)
  deriving ToJson, FromJson, Inhabited

abbrev WireName := List Part

private def encodeName (n : Name) : WireName :=
  match n with
  | .anonymous => []
  | .str p s => .text s :: encodeName p
  | .num p i => .number i :: encodeName p

private def decodeName : WireName → Name
  | [] => .anonymous
  | .text s :: xs => .str (decodeName xs) s
  | .number i :: xs => .num (decodeName xs) i

inductive Univ where
  | zero | succ (u : Univ) | max (u v : Univ) | imax (u v : Univ) | param (n : WireName)
  deriving ToJson, FromJson, Inhabited

private def encodeLevel : Level → Except String Univ
  | .zero => pure .zero
  | .succ u => return .succ (← encodeLevel u)
  | .max u v => return .max (← encodeLevel u) (← encodeLevel v)
  | .imax u v => return .imax (← encodeLevel u) (← encodeLevel v)
  | .param n => pure (.param (encodeName n))
  | .mvar _ => throw "unresolved universe"

private def decodeLevel : Univ → Level
  | .zero => .zero
  | .succ u => .succ (decodeLevel u)
  | .max u v => .max (decodeLevel u) (decodeLevel v)
  | .imax u v => .imax (decodeLevel u) (decodeLevel v)
  | .param n => .param (decodeName n)

inductive Node where
  | var (i : Nat) | sort (u : Univ) | const (n : WireName) (us : List Univ)
  | app (f a : Nat) | lam (t b : Nat) | pi (t b : Nat) | letE (t v b : Nat)
  | natLit (v : Nat) | strLit (v : String) | proj (n : WireName) (i e : Nat)
  deriving ToJson, FromJson, Inhabited

structure Certificate where
  nodes : Array Node
  root : Nat
  deriving ToJson, FromJson

private structure Encoder where
  index : Std.HashMap Expr Nat := {}
  nodes : Array Node := #[]
  deriving Inhabited

private partial def encode (env : Environment) (e : Expr) : StateT Encoder (Except String) Nat := do
  if let some i := (← get).index[e]? then return i
  let pack := encode env
  if let .mdata _ body := e then return ← pack body
  if let .const n us := e then
    -- Tactics can introduce auxiliary local lemmas. Transport their bodies, never their environment.
    if (env.getModuleIdxFor? n).isNone then
      if let some ci := env.find? n then
        if let some value := ci.value? then
          let i ← pack (value.instantiateLevelParams ci.levelParams us)
          modify fun s => { s with index := s.index.insert e i }
          return i
  let node : Node ← match e with
    | .bvar i => pure (Node.var i)
    | .sort u => pure (Node.sort (← liftM (encodeLevel u)))
    | .const n us => pure (Node.const (encodeName n) (← liftM (us.mapM encodeLevel)))
    | .app f a => pure (Node.app (← pack f) (← pack a))
    | .lam _ t b _ => pure (Node.lam (← pack t) (← pack b))
    | .forallE _ t b _ => pure (Node.pi (← pack t) (← pack b))
    | .letE _ t v b _ => pure (Node.letE (← pack t) (← pack v) (← pack b))
    | .lit (.natVal v) => pure (Node.natLit v)
    | .lit (.strVal v) => pure (Node.strLit v)
    | .proj n i b => pure (Node.proj (encodeName n) i (← pack b))
    | _ => throw "expected a closed kernel expression"
  let s : Encoder ← get
  let i := s.nodes.size
  set ({ nodes := s.nodes.push node, index := s.index.insert e i } : Encoder)
  return i

private def atIndex (xs : Array Expr) (i : Nat) : Except String Expr :=
  match xs[i]? with
  | some e => pure e
  | none => throw "invalid certificate index"

private def decode (cert : Certificate) : Except String Expr := do
  let mut xs : Array Expr := #[]
  for node in cert.nodes do
    let child := atIndex xs
    let e : Expr ← match node with
      | .var i => pure (.bvar i)
      | .sort u => pure (.sort (decodeLevel u))
      | .const n us => pure (.const (decodeName n) (us.map decodeLevel))
      | .app f a => pure (.app (← child f) (← child a))
      | .lam t b => pure (.lam .anonymous (← child t) (← child b) .default)
      | .pi t b => pure (.forallE .anonymous (← child t) (← child b) .default)
      | .letE t v b => pure (.letE .anonymous (← child t) (← child v) (← child b) false)
      | .natLit v => pure (.lit (.natVal v))
      | .strLit v => pure (.lit (.strVal v))
      | .proj n i b => pure (.proj (decodeName n) i (← child b))
    xs := xs.push e
  atIndex xs cert.root

def save (name : Name) : Elab.Command.CommandElabM Unit := do
  let env ← getEnv
  let some ci := env.find? name | throwError "proof declaration missing"
  let some value := ci.value? | throwError "proof body missing"
  let (root, s) ← ofExcept ((encode env value).run {})
  IO.FS.writeFile "/proof.json" (toJson (Certificate.mk s.nodes root)).compress

def check (target : Name) : Elab.Command.CommandElabM Unit := do
  let data ← IO.FS.readFile "/proof.json"
  let cert : Certificate ← ofExcept ((Json.parse data).bind fromJson?)
  let proof ← ofExcept (decode cert)
  let name := `physicsbenchVerified
  let decl := Declaration.thmDecl { name, levelParams := [], type := mkConst target, value := proof }
  match (← getEnv).addDeclCore 20000000 decl none (doCheck := true) with
  | .error _ => throwError "certificate does not prove the required proposition"
  | .ok env => setEnv env
  for ax in (← collectAxioms name) do
    unless #[`propext, `Quot.sound, `Classical.choice].contains ax do
      throwError "unapproved axiom in verified certificate: {ax}"
  IO.println "PHYSICSBENCH_KERNEL_VERIFIED"

end PhysicsBenchCertificate
