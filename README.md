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

## Real runs

On the `evm-invariant-harness` repository, run directory by directory:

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
```

```
$ solmut --project . --src src/harness
solmut 0.1.0
  project: evm-invariant-harness
  forge:   /home/sandbox/.foundry/bin/forge

7 killed, 2 survived, 0 unbuildable, 0 stopped by timeout
score: 77.8%

SURVIVORS
  src/harness/InvariantBase.sol:20 eq->ne
  src/harness/InvariantBase.sol:25 true->false
```

Both runs are from 20 December 2026, version 0.1.0, with no edits. Together: 38 mutants, 34 killed, 4 survived, 89.5%.

**The second number was 11.1% when it was first measured.** That first run is the
reason this tool exists: eight of the harness library's nine mutation sites
survived, because the fuzz suites drive the mocks and never call the library
directly. The library is the part a reader is meant to copy into their own
project, so it was the least tested code in the repository. Writing
`test/HarnessLibrary.t.sol` against it, sixteen tests calling actors, the ghost
ledger, the amount bound and the four assertion helpers directly, took the same
run to 77.8%. The two survivors left are the fork path, which needs a real RPC
and is not exercised offline.

That is the loop the tool is for: measure, read the survivors, write the test
that would have caught them, measure again. A tool that reports 93% on one
directory and 11% on the directory next to it is doing its job.

## What a survivor means

A survivor is a change the suite did not notice. Either a test is missing, or the mutant is equivalent and no test can kill it. The first is the useful case: it names the test to write.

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
