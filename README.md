# solmut

[![ci](https://github.com/bugshunter666/solmut/actions/workflows/ci.yml/badge.svg)](https://github.com/bugshunter666/solmut/actions/workflows/ci.yml)

Mutation testing for Solidity: change the contract one line at a time, run the Foundry tests, and see which changes the tests do not notice.

```
pipx install git+https://github.com/bugshunter666/solmut
```

Coverage says a line ran. It does not say the test would fail if that line were wrong. `solmut` asks the harder question: flip a comparison, swap `&&` for `||`, turn `true` into `false`, run `forge test`, and record whether the suite noticed.

## Use

```sh
solmut --project . --src src
solmut --project . --src src --json
solmut --project . --limit 10          # a quick look, ten mutants
```

It needs a Foundry project: a `foundry.toml`, a `src` directory, and a `test` directory whose suite passes before anything is mutated. It copies the project to a temporary directory and mutates the copy, so your working tree is never touched.

## A real run

On the `evm-invariant-harness` repository, mutating `src/mocks` only:

```
$ solmut --project . --src src/mocks
solmut 0.1.0
  project: evm-invariant-harness
  forge:   /home/sandbox/.foundry/bin/forge

27 killed, 2 survived, 0 unbuildable, 0 stopped by timeout
score: 93.1%

SURVIVORS
  src/mocks/MockToken.sol:32 true->false
  src/mocks/MockToken.sol:42 ne->eq

a survivor is a change the tests did not notice: either the test is
missing, or the mutant is equivalent and cannot be killed
```

That is what the tool printed on 20 December 2026, version 0.1.0, with no edits. Both survivors are in a mock token the harness uses as a prop, not in the contracts under test, which is why the score is high and the two survivors are not alarming.

`--json` prints the same facts:

```json
{
  "project": "evm-invariant-harness",
  "mutants": 29,
  "killed": 27,
  "survived": 2,
  "timeouts": 0,
  "skipped_unbuildable": 0,
  "score_percent": 93.1,
  "survivors": ["src/mocks/MockToken.sol:32 true->false", "src/mocks/MockToken.sol:42 ne->eq"]
}
```

## Exit codes

| code | meaning |
| --- | --- |
| 0 | every measured mutant was killed |
| 1 | at least one mutant survived |
| 2 | the tool could not run: no `forge`, no `foundry.toml`, or the suite does not pass before mutation |

## What counts as what

- **Killed**: the suite fails after the change. That includes a test that reverts, and a test that hangs until the per-mutant timeout.
- **Survived**: the suite still passes. Either a test is missing, or the mutant is equivalent and no test can kill it.
- **Unbuildable**: the change does not compile. It is counted separately and left out of the score, because a syntax error is not a kill and counting it as one would claim coverage the tests do not have.

## What it mutates

Comparisons (`<` with `<=`, `>` with `>=`, `==` with `!=`), boolean operators (`&&` with `||`), `+` with `-`, and `true` with `false`. Text inside comments and string literals is blanked before the search, so a `// a < b` comment or a `require(..., "a < b")` message never becomes a site: those cannot change behaviour, and counting them would deflate the score for a reason no test can fix.

## Limits

- It is a **textual** mutator, not an AST one. It matches operators in the stripped source, so a change it makes is always syntactically local, but it does not understand types: flipping a comparison on a `bytes32` still produces a mutant, it just will not compile, and then it is skipped.
- It **needs Foundry and a passing suite**. A project whose tests already fail has nothing to measure, and the tool says so instead of producing a number.
- Each mutant costs a build and a test run. A large project takes a long time; `--limit` exists for a quick look, and the score from a limited run is not the project's score.
- **Equivalent mutants cannot be killed** and stay in the denominator on purpose. Deleting them by hand would let the score be improved by editing the list rather than the tests.
- It says nothing about **whether the contracts are correct**. A high score means the tests would notice small changes; it does not mean the invariants the tests check are the right ones.
- Invariant tests that are themselves flaky will show up as noise here, not as kills.

## Tests

```sh
python3 -m unittest discover -s tests
```

The tests cover the mutator: comments and strings blanked without moving offsets, sites found only in code, applying a site to the wrong file refused, `<=` not turned into `<=<`, and vendored `lib/` and build directories left out of the scan. The suite needs no compiler and no network.

## License

MIT.
