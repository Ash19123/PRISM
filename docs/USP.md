# PRISM — what is different

Most task factories stop at "an LLM wrote a task and a test, and the test passes with the solution". PRISM treats
a task as a **claim that must carry its own proof**.

## 1. A task is not "certified" unless all seven checks passed

`provenance · novelty · baseline(nop) · oracle · regression · mutation · diversity`. `overall_status` is *derived*
by the certificate model — it cannot be set by hand — and a check that never ran stays `not_run`, which makes the
certificate `incomplete`. Certificates are sealed with a sha256 over canonical JSON (`scripts/verify_certificate.py`).

## 2. Novelty is checked statically *and* dynamically

* **Static:** API-name collisions; concept terms co-occurring inside a single public API doc unit (rejecting);
  docs/tests overlap (informational); TF-IDF nearest existing APIs shown as evidence.
* **Dynamic:** every feature test must **fail on the untouched baseline**. If a test already passes, the behaviour is
  not new.

## 3. Real rejected examples

| Candidate | Outcome | Why (recorded evidence) |
|---|---|---|
| `choice-ignore-case` (negative control) | Rejected at stage 7 (novelty) | `click.core.Context :param token_normalize_func:` (`src/click/core.py:213`) already documents the capability. |
| `choice-metavar-fix` (negative control) | Rejected at stage 6 | Declared `bugfix`; the scope is feature tasks only. |
| `option-at-most` (an earlier generated version) | Rejected at stage 11 (proof) | Its patch broke 8 existing tests. The reserve candidate was promoted and the operator was then fixed. |

## 4. Mutation testing is the test-strength gate, and survivors are surfaced

AST-based mutants restricted to lines the patch added, run in Docker against the feature tests. Threshold: >= 80% over
>= 8 mutants. Surviving mutants appear in the Proof Laboratory with file, line, operator and code. The committed run
killed 85 of 85.

## 5. Diversity is structural, not just textual

Compared on behavioural category, affected symbols, API surface, scenarios, interactions and files; TF-IDF text
similarity is only a supporting signal. Selection is greedy by priority and explained per pair.

## 6. Official Harbor validation, safe execution, honest UI

Harbor 0.25.0 itself runs `nop` (reward 0.0) and `oracle` (reward 1.0), and partial solutions get partial credit. Generated code only runs in network-less,
resource-limited, capability-dropped containers. Every UI number is read from persisted run evidence; nothing is simulated.
