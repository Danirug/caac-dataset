# nestjs-cqrs-clean-arch-example — baseline review

Review date: 2026-12-07

**AI-assisted static source review, verified against the source and
accepted by the maintainer on 2026-12-07. Not an independent second-rater
assessment.** The source was read statically; the dependency figures below
were produced by `scripts/test_dependency_rules.py` under Node 22.23.5 and
are reproducible, but the layer mapping and the R04/R07–R10 readings are
judgements, not measurements.

## Decision

This project is the second tuning project. Its domain and application layers
carry pre-existing R05 and R06 violations that are structural rather than
accidental: `@nestjs/cqrs` is the project's event mechanism, and MikroORM
transaction handling reaches into the command handlers.

Those 26 edges are recorded in
`rules/nestjs-cqrs-clean-arch-example.known-violations.json` and ignored by
the configured gate, so the tool can now detect a *new* R05 or R06 site.
**R05 and R06 are still not seeded in this project.** The reason is label
ambiguity, not tooling: with 21 framework edges and 5 persistence edges
already present in the baseline, a rater cannot reliably attribute a
single introduced violation to the sample rather than to the surrounding
code, which defeats the single-violation labelling the dataset depends on.

## Identity and evidence provenance

| Item | Value |
| --- | --- |
| Project | `nestjs-cqrs-clean-arch-example` |
| Baseline SHA | `4c889fc3ba0d413d119cb297f6dbc19c4091d9ac` |
| Upstream | `boy672820/nestjs-cqrs-clean-arch-example` |
| Source inspected | Working tree of the pinned submodule, clean |
| Build/test evidence | `baseline-reports/nestjs-cqrs-clean-arch-example/20261206T155242438763Z/` |
| Dependency evidence | `baseline-reports/nestjs-cqrs-clean-arch-example/architecture-4c889fc/` |
| Rule set | `rules/rules.yaml` |
| Configuration | `rules/nestjs-cqrs-clean-arch-example.dependency-cruiser.cjs` |
| Probe cases | `rules/nestjs-cqrs-clean-arch-example.probes.json` |
| Known violations | `rules/nestjs-cqrs-clean-arch-example.known-violations.json`, sha256 `aef35ee7d6ba6f0d903448c0515c0f71177341d8590d21c0d228d3942a8d2e49` |
| Source roots | `src`, `libs` |
| Node | 22.23.5, pinned in `.nvmrc` |
| Licence | MIT |

Recorded baseline run: lint FAIL (known: 77 prettier errors in 10 files,
mostly migrations), typecheck PASS, test PASS with 33 tests in 9 suites,
build PASS, working tree CLEAN.

## Architecture mapping

| Path | Layer | Responsibility |
| --- | --- | --- |
| `src/modules/account/domain/**` | domain | Account, Wallet, Transaction, User aggregates and value types; balance, transfer, lock and open invariants. |
| `src/modules/account/domain/repositories/**` | domain | Four port interfaces; signatures use only domain types, `string`, `Promise` and `null`. |
| `src/modules/account/application/commands/**` | application | Commands, `@CommandHandler` handlers orchestrating ports and domain methods, and result DTOs. |
| `src/modules/account/application/adapters/**` | application | `IAuthenticatorService`, `IContractService` output ports. |
| `src/modules/account/application/sagas/**` | application | Maps `AccountTransferredEvent` to `CreateHistoryCommand`. |
| `src/modules/account/infrastructure/respositories/**` | infrastructure | MikroORM adapters implementing the domain ports. Note the spelling. |
| `src/modules/account/infrastructure/adapters/**` | infrastructure | JWT/otplib and `@libs/ethers` wrappers. |
| `src/modules/account/interface/**` | presentation | Controllers, request DTOs, Swagger decorators, guards. |
| `src/common/errors/**` | domain | Domain-named exceptions used by the aggregates. See the R05 attribution note. |
| `src/common/database/enum.ts` | domain | **Decision:** classified by content as shared domain types — two plain string enums, no imports. The only file under `src/common/database` treated this way. |
| `src/common/database/{entities,repositories,decorators}/**` | infrastructure | MikroORM entities, `EntityRepository` subclasses, and the `Transactional` decorator. |
| `src/common/decorators`, `pipes`, `validators` | presentation | `createParamDecorator`, `PipeTransform`, `class-validator` constraints. |
| `src/config/**`, `src/core/**`, `src/database/migrations/**` | infrastructure | Environment config, composition, MikroORM migrations. |
| `libs/auth/src/**`, `libs/ethers/src/**` | infrastructure | Auth guards and composition; blockchain SDK wrapper. |
| `src`, root files | composition | `main.ts`, `app.module.ts`, `main.config.ts`, `mikro-orm.config.ts`, the `*.module.ts` files, `account.constants.ts`. Matched by no rule. |

### UNCERTAIN, and how each is treated

| Path | Why uncertain | Treatment |
| --- | --- | --- |
| `src/modules/user/**` | No layers at all: controller, a service holding `EntityManager`, and DTOs in one flat folder. | **Decision: out of scope for seeding.** Matched by none of the configured patterns. |
| `src/common/abstracts` | `CommandHandlerAbstract` is application; `CommandResultAbstract` carries `@ApiProperty` Swagger metadata, which is presentation. | Mapped to application. The Swagger coupling is noted, not ruled on. |
| `src/modules/account/domain/factories` | Construct aggregates, which is domain work, but all three are `@Injectable()` and two inject `EventPublisher`. | Kept in domain, which is why they appear in the R05 count. |
| `libs/auth/src` | `auth.module.ts` and the interfaces are composition; `guards/` are presentation. | Mapped to infrastructure. |
| `src/common/errors` | Domain names, but all ten extend NestJS HTTP exceptions. | Mapped to domain, which is why ten R05 edges land here rather than on `domain/account.ts`. |

## Dependency classifications

| Dependency | Classification |
| --- | --- |
| `@nestjs/*` (`common`, `cqrs`, `swagger`, `config`, `jwt`, `core`, `event-emitter`) | Framework. Prohibited in domain by R05. |
| `@mikro-orm/*` (`core`, `postgresql`, `nestjs`, `migrations`) | Persistence. Prohibited in domain and application by R06. |
| `src/common/database/**` except `enum.ts` | **Project-specific approximation.** These project-owned modules are used as R06 targets so that the `Transactional` chain is caught. dependency-cruiser reports direct edges, and the `@mikro-orm/postgresql` import sits one module further in, inside `transactional.decorator.ts`. Treating the directory as a persistence target is therefore a stand-in for transitive ORM dependence, not a literal reading of R06. It will also flag a domain or application import of any future non-ORM file placed in that directory. |
| `class-validator`, `class-transformer` | Validation/serialization. Present only in presentation and application result DTOs; not in domain, so no R05 effect here. |
| `ethers`, `bignumber.js`, `ulid`, `otplib`, `rxjs` | General-purpose or external SDK libraries, not frameworks or persistence under these rules. |

## Pre-existing violations

Measured at `4c889fc` over source roots `src` and `libs`: **183 modules, 500
dependencies, 26 violations**, all recorded as known and ignored by the gate.
No unresolved imports.

### R05 — domain framework coupling: 21 edges

Eleven in the account domain:

| File:line | Import |
| --- | --- |
| `src/modules/account/domain/account.ts:1` | `AggregateRoot` from `@nestjs/cqrs`, used at `:25 extends AggregateRoot` |
| `src/modules/account/domain/wallet.ts:1` | `AggregateRoot` from `@nestjs/cqrs`, used at `:45` |
| `src/modules/account/domain/events/account-locked.event.ts:1` | `IEvent` from `@nestjs/cqrs` |
| `src/modules/account/domain/events/account-opened.event.ts:1` | `IEvent` from `@nestjs/cqrs` |
| `src/modules/account/domain/events/account-transferred.event.ts:1` | `IEvent` from `@nestjs/cqrs` |
| `src/modules/account/domain/events/wallet-created.event.ts:1` | `IEvent` from `@nestjs/cqrs` |
| `src/modules/account/domain/factories/account.factory.ts:1` | `Injectable` from `@nestjs/common` |
| `src/modules/account/domain/factories/account.factory.ts:2` | `EventPublisher` from `@nestjs/cqrs` |
| `src/modules/account/domain/factories/wallet.factory.ts:1` | `Injectable` from `@nestjs/common` |
| `src/modules/account/domain/factories/wallet.factory.ts:2` | `EventPublisher` from `@nestjs/cqrs` |
| `src/modules/account/domain/factories/transaction.factory.ts:1` | `Injectable` from `@nestjs/common` |

Ten in `src/common/errors`, one per file, each at line 1, importing
`BadRequestException`, `ConflictException`, `NotFoundException` or
`UnprocessableEntityException` from `@nestjs/common`:
`account-already-locked`, `account-already-opened`, `account-is-locked`,
`already-exists-wallet`, `cannot-transfer-to-same-account`,
`insufficient-funds`, `not-enable-2fa`, `not-found-account`,
`not-found-wallet`, `zero-amount`.

**Attribution note.** `src/modules/account/domain/account.ts:2-9` imports six
of these exceptions through the `@common/errors` barrel. A hand count that
treats that statement as one site gives 11 + 1 = 12. The tool attributes the
framework edge to each exception file, because that is where the
`@nestjs/common` import is defined, which gives 11 + 10 = **21**. The tool
figure is the correct one under `rules.yaml`, which directs the reader to
"resolve path aliases and barrel re-exports to identify the module that
defines the referenced symbol". The arithmetic reconciles; only the point of
attribution moves.

### R06 — inner persistence coupling: 5 edges

| File:line | Import |
| --- | --- |
| `src/modules/account/application/commands/create-wallet.handler.ts:4` | `UniqueConstraintViolationException` from `@mikro-orm/core` |
| `src/modules/account/application/commands/withdraw.handler.ts:4` | `Transactional` from `@common/database/decorators`, applied at `:27` |
| `src/modules/account/application/commands/lock-account.handler.ts:5` | same, applied at `:26` |
| `src/modules/account/application/commands/transfer.handler.ts:5` | same, applied at `:19` |
| `src/modules/account/application/commands/open-account.handler.ts:5` | same, applied at `:19` |

`src/common/database/decorators/index.ts` re-exports
`transactional.decorator.ts:1`, which imports `EntityManager` from
`@mikro-orm/postgresql`.

## R01–R10 review

"No violation found" means under the supplied definitions at this baseline.

| Rule | Finding | Evidence |
| --- | --- | --- |
| R01 — domain → infrastructure | **No violation found** | No domain file resolves to an infrastructure module. `domain/transaction.ts:1` imports `@common/database/enum`, classified as shared domain types by content. Classified by path it would be one violation. |
| R02 — domain → application | **No violation found** | No domain file imports from `application/`. |
| R03 — application → presentation | **No violation found** | Direction is correct throughout: controllers import commands and results from `application/`, never the reverse. |
| R04 — presentation bypasses use cases | **No violation found** in the account module | Every handler in `interface/account.controller.ts` and `interface/wallet.controller.ts` delegates with `this.commandBus.execute(new XCommand(...))`. The only non-delegating handler is `account.controller.ts:48-50`, which returns the string `'test'` and performs no persistence. Out of scope, noted: `src/modules/user/user.controller.ts` calls `UserService`, which uses `EntityManager` and `persistAndFlush` directly (`user.service.ts:20-28`). |
| R05 — domain framework coupling | **Violations found: 21** | See above. Recorded as known, not seeded. |
| R06 — inner persistence coupling | **Violations found: 5** | See above. Recorded as known, not seeded. |
| R07 — use cases bypass inward-owned abstractions | **No violation found** | All eight handlers receive ports through `InjectionToken` and call only declared operations: `transfer.handler.ts:12-15` injects `IAccountRepository`; `withdraw.handler.ts:14-22` injects `IAccountRepository`, `ITransactionRepository`, `IContractService` and `TransactionFactory`. `create-wallet.handler.ts:49` catches `UniqueConstraintViolationException` from `@mikro-orm/core`, but the persistence operation itself still goes through `IWalletRepository.create`. That import is the R06 site already recorded at `create-wallet.handler.ts:4`; it is not a second finding under R07. |
| R08 — application executes external I/O directly | **No violation found** | Persistence goes through repository ports; the blockchain call is `this.contractService.transfer(...)` at `withdraw.handler.ts:35`, a port. No filesystem, network, email or broker call appears in a handler. **Flagged for the second assessor:** `@Transactional()` replaces the decorated method with a wrapper that walks every own property of the handler instance, and every enumerable key of each, looking for the first value that is an `instanceof` MikroORM `EntityManager`. On finding one it calls `em.transactional(...)`, swaps the live `EntityManager` for the transaction-scoped one, and runs the original method inside that transaction; if it finds none it silently runs the method untransacted. A rater could reasonably read this as application code opening and driving a database transaction outside any port, rather than as a passive annotation. It is already counted under R06. |
| R09 — presentation owns business decisions | **No violation found** | Request DTOs check format only: `transfer.dto.ts:9` `@IsNumberString({ no_symbols: true })`, `withdraw.dto.ts:16` `@IsEthereumAddress()`; `UlidValidationPipe` checks ULID syntax. Business policy is in the domain: `domain/account.ts:45-67` owns the locked-account, same-account, zero-amount and insufficient-funds decisions and emits the event. |
| R10 — inner infrastructure construction | **No violation found** | Handlers construct domain objects, factories and result DTOs. Concrete repositories and `EntityManager` are constructed in infrastructure and the Nest modules. **Noted for the second assessor:** `domain/wallet.ts:69` calls `HDNodeWallet.createRandom(password)` and `:86` `HDNodeWallet.fromPhrase(phrase, password)`, so the domain constructs an `ethers` SDK object. Both are local key derivation and perform no I/O — no network, filesystem or database access — so this is not infrastructure construction under R10 as written. It is recorded here because a second rater may read "constructed infrastructure dependency" more broadly. |

## Eligibility for seeding

| Rule | Eligible | Reason |
| --- | --- | --- |
| R01 | **Yes** | Clean baseline; direct-path and path-alias probes both discriminate. |
| R02 | **Yes** | Clean baseline; probe discriminates. |
| R03 | **Yes** | Clean baseline; direct-path and barrel probes both discriminate. |
| R04 | **Yes** | Clean baseline. Not statically detectable; seeded samples need manual labelling. |
| R05 | **No — not seeded** | 21 pre-existing edges. The tool can now detect a new site, but a rater cannot reliably attribute one introduced violation against that background. Label ambiguity, not tooling. |
| R06 | **No — not seeded** | 5 pre-existing edges. Same reason. |
| R07 | **Yes** | No violation at baseline. Not statically detectable; seeded samples need manual labelling. |
| R08 | **Yes** | No violation at baseline. Not statically detectable. |
| R09 | **Yes** | No violation at baseline. Not statically detectable. |
| R10 | **Yes** | No violation at baseline. Not statically detectable; the `HDNodeWallet` note above should be settled before labelling R10 samples. |

## Seeding constraints

These constraints keep a seeded sample attributable to exactly one rule
under the configured gate.

- **R01** samples target `src/modules/account/infrastructure/` or
  `src/config/`, never `src/common/database/`. A domain import of
  `src/common/database/**` fires R01 **and** R06, because that directory is
  in the target set of both rules.
- **R03** samples target `src/modules/account/interface/` only. `libs/auth`
  is mapped to infrastructure even though its `guards/` are presentation
  code, so a sample pointed there would be recorded as the wrong layer.
- **R07** and **R08** samples are placed in handlers created by the feature
  task, not in the four handlers that already carry `@Transactional()`
  (`withdraw`, `lock-account`, `transfer`, `open-account`).
- **R08** samples use non-database I/O — an HTTP call, a file write, an
  email send — so the finding cannot be confused with the recorded
  `@Transactional()` R06 sites.
- **R10** samples are placed in command handlers, not in
  `src/modules/account/domain/wallet.ts`, which already constructs an
  `ethers` `HDNodeWallet`.
- **No feature task changes SQL, entity mappings or migrations.** Those
  paths have no runtime validation in this pilot.

## Observations outside the ten rules

Recorded without judgement. None of these is a finding under R01–R10; they
are listed so a second assessor sees them.

- `application/commands/verify-2fa-token.handler.ts:46` —
  `if (user.otpSecret === null) { throw new NotEnable2faException(); }`.
  The "2FA is not enabled" rule exists only here.
- `application/commands/verify-2fa-token.handler.ts:58` —
  `if (account.isLocked) { throw new AccountIsLockedException(); }`,
  duplicating a check the domain also makes at `domain/account.ts:46`,
  `:70` and `:89`, and throwing a different exception type than the domain
  does.
- NestJS HTTP exceptions thrown directly from handlers:
  `UnauthorizedException` at `transfer.handler.ts:29` and
  `verify-2fa-token.handler.ts:42`, `ForbiddenException` at
  `verify-2fa-token.handler.ts:66`. `create-history.handler.ts:26` throws a
  bare `Error('Account not found')`.
- Clock and identifier generation inside the domain: `new Date()` at
  `domain/account.ts:94` and `domain/factories/transaction.factory.ts:27-28`;
  `ulid()` at `domain/factories/account.factory.ts:18` and
  `domain/wallet.ts:102`.
- `@Public()` applied at `interface/account.controller.ts:46`, `:57` and
  `:74`, covering `test`, `withdraw` and `transfer`, which bypasses the
  global auth guard on two money-moving endpoints.
- `accountId` is unvalidated at `interface/account.controller.ts:101`,
  `:115` and `:133`, while `destAccountId` at `:79` goes through
  `UlidValidationPipe`. The `x-2fa-token` header at `:134` is read raw with
  no DTO or validation.
- `application/sagas/account.saga.ts:10-17` subscribes to the domain event
  stream with `@Saga()`, `ofType(AccountTransferredEvent)` and `rxjs` `map`,
  emitting `CreateHistoryCommand`, so history creation is a side effect of
  transfer driven from application code.

## Configuration-test results

10 of 10 probes pass, script exit 0.

| Probe | Expected | Purpose |
| --- | --- | --- |
| `allowed-domain-import` | none | A legitimate domain import stays clean. |
| `R01` | R01 | Relative path into `infrastructure/respositories`. |
| `R01-via-path-alias` | R01 | `@config/app/app.config.service`, exercising tsconfig alias resolution. |
| `R02` | R02 | Domain importing an application command. |
| `R03` | R03 | Application importing a presentation DTO by direct path. |
| `R03-via-barrel` | R03 | The same target through `../interface/dto/index.ts`, exercising barrel resolution. |
| `R05` | R05 | A framework import in domain from a file with no known edge. |
| `R05-known-edge-from-new-file` | R05 | Repeats `@nestjs/cqrs`, an existing known target, from a new file. Confirms `--ignore-known` suppresses only the recorded `from`/`to` pairs and a new site still fires. |
| `R06` | R06 | `@mikro-orm/postgresql` in application. |
| `unresolved-import` | unresolved-imports | A missing module. Meaningful now that `libs` is copied and the baseline has no unresolved imports. |

Noted during probe design: a domain import of `@common/database/entities`
trips **both** R01 and R06, because that directory is in the target set of
each. This is a consequence of the project-specific R06 approximation
described above, not a defect.

## Limitations

1. The known-violations file is matched by `from`/`to` path pair and rule
   name. It is portable because `options.preserveSymlinks` keeps external
   paths as `node_modules/...` rather than resolving the workspace symlink
   to an absolute machine path. `scripts/test_dependency_rules.py` never
   writes this file; regenerating it is a deliberate, reviewed step, and its
   sha256 is recorded in `results.json` with every run.
2. PostgreSQL runtime validation was not performed. Samples that change SQL,
   MikroORM mappings or migrations need database validation before
   acceptance.
3. R04 and R07–R10 readings are a first pass by static reading only. None of
   them is enforced by the configured rules; samples seeded against them
   must be labelled by hand.
4. `src/modules/user` has no layers and is excluded from seeding. Its
   direct `EntityManager` use is recorded above but not gated.
