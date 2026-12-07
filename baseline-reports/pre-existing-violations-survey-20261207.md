# Pre-existing violations survey — eight source projects

Survey date: 2026-12-07

**This is an AI-assisted static reading of the source, not an independent
review and not a second-rater assessment.** No project was installed, built
or executed for this survey; every count below comes from reading import
statements and resolving them by hand against each project's `tsconfig.json`
path aliases and barrel files.

**Scope limit: only R01, R02, R03, R05 and R06 were assessed.** These are the
five rules in `rules/rules.yaml` marked `static_detectable: true` whose
violation condition is an import edge. **R04 and R07–R10 were not assessed**
in this survey; they require reading execution paths and judging
responsibility, not resolving imports. Their absence here is not evidence
that a project satisfies them.

Rules are applied as written in `rules/rules.yaml`, with no project-specific
exceptions.

## Counting convention

A count is the number of **direct import edges**, with path aliases and
barrel re-exports resolved to the module that *defines the referenced
symbol*, as `rules.yaml` instructs:

> Resolve path aliases and barrel re-exports to identify the module that
> defines the referenced symbol.

Where a barrel makes a prohibited package *reachable* but the referenced
symbol itself is defined in a clean module, two numbers are given:
`direct / reachable`. dependency-cruiser follows the module edge and will
report the reachable figure; a symbol-level reading reports the direct one.
This distinction is the single largest source of disagreement between a
hand count and a tool count, and is called out per project.

Layer assignment is stated per project, because the counts depend on it.

---

## domain-driven-hexagon

**Layering: partly.** `src/modules/*/domain` and `src/modules/*/database` are
clean, and `src/modules/wallet/application` exists. But the user module has
no application folder: each `commands/<name>/` directory holds the command,
the service (application) **and** `*.http.controller.ts`,
`*.cli.controller.ts`, `*.message.controller.ts`, `*.graphql-resolver.ts`
and request DTOs (presentation) side by side.

Could not assign: `commands/*/` and `queries/*/` (application and
presentation mixed), `src/libs/{utils,types,decorators,guard}`.

Assignment used: `libs/ddd` and `libs/exceptions` = domain shared kernel;
`libs/application` and `libs/ports` = application; `libs/db` =
infrastructure; `libs/api` = presentation.

| Rule | Count | Examples |
|---|---|---|
| R01 | 0 | — |
| R02 | 4 | `src/libs/ddd/aggregate-root.base.ts:4` (`@libs/ports/logger.port`), `:5` (`../application/context/AppRequestContext`); `src/libs/ddd/domain-event.base.ts:4`; `src/libs/exceptions/exception.base.ts:1` |
| R03 | 0 | — |
| R05 | 1 / 8 | `src/libs/ddd/aggregate-root.base.ts:3` — `EventEmitter2` from `@nestjs/event-emitter`. Through the `@libs/ddd` barrel this is reachable from 8 domain files, e.g. `src/modules/user/domain/user.entity.ts:1`, `src/modules/wallet/domain/wallet.entity.ts:1` |
| R06 | 3 | `src/libs/application/context/AppRequestContext.ts:2` (`DatabaseTransactionConnection`, slonik); `src/modules/user/queries/find-users/find-users.query-handler.ts:5` (`InjectPool`, nestjs-slonik), `:6` (`DatabasePool, sql`, slonik) |

Framework decorators or base classes in domain: no decorators on module
entities, but `AggregateRoot` is a base class holding `EventEmitter2`.
ORM types in domain: no. In application: yes — the query handler writes raw
slonik SQL.

## typescript-clean-architecture

**Layering: yes**, though the folder names are inverted and will mislead a
rule author: `src/application/` is the HTTP presentation layer, the
application services are `src/core/service/`, and the domain is
`src/core/domain/`.

Could not assign: `src/core/common` (mixes entity and value-object bases
with `api/CoreApiResponse.ts` and the message/command/query buses),
`src/application/di`, `src/infrastructure/transaction`.

| Rule | Count | Examples |
|---|---|---|
| R01 | 0 | — |
| R02 | 0 | — |
| R03 | 0 | — |
| R05 | 9 (+1) | `src/core/domain/user/entity/User.ts:8` (class-validator); `src/core/domain/post/entity/Post.ts:9` (class-validator); `src/core/domain/media/usecase/dto/MediaUseCaseDto.ts:4` (`Exclude, Expose, plainToClass`, class-transformer). The +1 is `src/core/common/util/class-validator/ClassValidator.ts:2` if `core/common` is counted as domain |
| R06 | 0 | — |

Framework decorators in domain: yes — class-validator field decorators on
every entity and class-transformer `@Exclude`/`@Expose` on use-case DTOs.
No NestJS, no ORM base classes. ORM types in domain or application: no;
typeorm, pg and minio are confined to `src/infrastructure`.

This is the cleanest separation of the eight. Its only R05 exposure is
validation and serialization decorators, which `rules.yaml` names
explicitly under R05.

## typescript-microservice-template

**Layering: yes** — `src/domain`, `src/application`, `src/infrastructure`,
`src/interfaces` is a textbook four-way split.

Could not assign: `src/cross_cutting/` (authentication, config,
error_handling, logging, metrics, tracing), `src/utils`.

| Rule | Count | Examples |
|---|---|---|
| R01 | 0 | — |
| R02 | 0 | — |
| R03 | 0 | — |
| R05 | 1 | `src/domain/task/TaskRepository.ts:1` — `injectable` from `tsyringe`, a DI container |
| R06 | 0 | — |

Framework decorators in domain: one, `@injectable()`. ORM types in domain or
application: no; mongoose is confined to
`src/infrastructure/persistence/mongodb`.

Caveat: the domain is very thin — `src/domain/user/` contains only an empty
`index.ts` — so low counts reflect sparse content as much as discipline.

## nestjs-clean-boilerplate

**Layering: partly.** `packages/*/domain` and `*/infrastructure` are
explicit, but there is no application folder: `use-cases/<name>/` holds the
use case **and** its controller together (`domain-event.controller.ts`,
`health-check.controller.ts`).

Could not assign: `use-cases/*/` (application and presentation mixed),
`src/packages/{branded-types,nest-provider-factory,nest-drizzle}` (framework
plumbing), `src/modules/shared-kernel/ports`.

| Rule | Count | Examples |
|---|---|---|
| R01 | 2 | `src/packages/outbox/domain/outbox-message.repository.ts:3` and `src/packages/outbox/domain/ports/domain-event-publisher.port.ts:3` — both import `DatabaseTransaction` from `@packages/outbox/infrastructure/database/drizzle.schema.js` |
| R02 | 0 | — |
| R03 | 0 | — |
| R05 | 0 / 3 | `BrandedInjectionToken` is defined in a clean file, but its barrel `@packages/nest-provider-factory/index.js` also exports `create-nest-provider.ts:1` which imports `@nestjs/common`. Sites: `outbox-message.repository.ts:1`, `domain-event-publisher.port.ts:2`, `event-emitter.port.ts:1` |
| R06 | 3 | the two R01 sites (`DatabaseTransaction` resolves to drizzle `PgTransaction`), plus `src/modules/shared-kernel/use-cases/health-check/health-check.use-case.ts:1` (`SharedKernelDatabase`) |

Framework decorators in domain: no. ORM types in domain and application: yes,
both — reached as type aliases from the drizzle schema rather than by
importing `drizzle-orm` directly, which is the indirection R06's
alias-and-re-export clause is written for.

## nestjs-cqrs-clean-arch-example

**Layering: yes** — `domain`, `application`, `infrastructure` and `interface`
per module under `src/modules/account`.

Could not assign: `src/modules/user` (no layers at all — controller, service
with `EntityManager`, and DTOs in one flat folder), `src/common/abstracts`
(`CommandHandlerAbstract` is application, `CommandResultAbstract` carries
Swagger metadata), `src/modules/account/domain/factories` (construct
aggregates but are `@Injectable()` with `EventPublisher`), `libs/auth/src`
(module and ports are composition, `guards/` are presentation).

Note the directory spelling `src/modules/account/infrastructure/respositories`.

| Rule | Count | Examples |
|---|---|---|
| R01 | 0 | `src/common/database/enum.ts` is classified by content as shared domain types (two plain string enums, no imports), so `domain/transaction.ts:1` is not a violation |
| R02 | 0 | — |
| R03 | 0 | direction is correct throughout: controllers import from `application/`, never the reverse |
| R05 | 11 direct + the `@common/errors` chain | `src/modules/account/domain/account.ts:1` (`AggregateRoot`, `@nestjs/cqrs`); `src/modules/account/domain/factories/account.factory.ts:1` (`Injectable`, `@nestjs/common`); `src/modules/account/domain/events/account-opened.event.ts:1` (`IEvent`, `@nestjs/cqrs`). All ten files under `src/common/errors` extend NestJS HTTP exceptions and are reached from `domain/account.ts:2-9` |
| R06 | 5 | `src/modules/account/application/commands/create-wallet.handler.ts:4` (`UniqueConstraintViolationException`, `@mikro-orm/core`); `withdraw.handler.ts:4`, `lock-account.handler.ts:5`, `transfer.handler.ts:5`, `open-account.handler.ts:5` (all `Transactional` from `@common/database/decorators`, which resolves to `@mikro-orm/postgresql`) |

Framework decorators in domain: yes — `@Injectable()` on all three factories,
and `Account`/`Wallet` extend `AggregateRoot` from `@nestjs/cqrs` and call
its inherited `.apply()` to emit events. ORM types in domain: no. In
application: yes, the five sites above.

Outside the ten rules, noted only: `@nestjs/swagger` `ApiProperty` appears in
four application result files and in `src/common/abstracts/command.result.abstrac.ts:1`,
so the application layer carries HTTP API documentation metadata; and
`src/modules/account/domain/wallet.ts:4` imports `HDNodeWallet` from
`ethers`, an external blockchain SDK, inside the domain.

## nestjs-clean-architecture-boilerplate

**Layering: partly.** `auth/domain`, `auth/application`, `auth/controller`
and `auth/infrastructure` are all present and well named, but two
domain-ish folders sit outside `domain/`.

Could not assign: `src/auth/entities` (holds `user.entity.ts`, the
aggregate — belongs in domain but is not there), `src/auth/services`
(`auth.service.ts`, only `@Injectable`, no clear role), `src/core/app.controller.ts`
and `src/core/app.service.ts` (Nest scaffolding).

| Rule | Count | Examples |
|---|---|---|
| R01 | 0 | — |
| R02 | 0 | — |
| R03 | **2** | `src/auth/application/use-cases/register/register.use-case.ts:3` and `src/auth/application/mappers/user.mapper.ts:1` — both import `UserResponseDto` from `../controller/dto/user.response.dto`, which is `@nestjs/swagger`-decorated presentation |
| R05 | 0 | — |
| R06 | 0 | — |

Framework decorators in domain: no — value objects and the aggregate are
plain TypeScript. ORM types in domain or application: no ORM anywhere; the
only repository is `in-memory-user.repository.ts`.

The two R03 hits are the cleanest textbook violations in the set: an
application use case importing a presentation response DTO.

## nestjs-clean-architecture-boilerplate-rezawr

**Layering: no.** There is a `users/domain` folder, but it contains
`user.service.ts` — an application service carrying `@Injectable()` that
imports the concrete ORM-backed repository. There is no application layer.

Could not assign: `src/users/adapters` (parent of both `api/` presentation
and `database/` infrastructure), `src/common` (`base.entity.ts` is a MikroORM
`@Entity` despite the generic name), `src/config/**`, `src/infra`.

| Rule | Count | Examples |
|---|---|---|
| R01 | **1** | `src/users/domain/user.service.ts:4` — `UserRepository` from `../adapters/database/user.repository`, the concrete class rather than the interface |
| R02 | 0 | no application layer exists to violate |
| R03 | 0 | — |
| R05 | **2** | `src/users/domain/user.service.ts:1` (`Inject, Injectable`, `@nestjs/common`), `:2` (`PinoLogger`, `nestjs-pino`) |
| R06 | 0 / 1 | the domain references `UserRepository`, a project class, not an ORM type; `@mikro-orm/core` `EntityManager` is one hop away in that file |

Framework decorators in domain: yes — `@Injectable()` on `UserService`.
ORM types in domain: not by direct import, but one hop away. The domain
*model* (`user.model.ts`) is clean plain TypeScript; the contamination is
entirely in the misplaced service.

## reference-architecture-node

Taken from the recorded review at
`baseline-reports/reference-architecture-node/baseline-review.md`, which
found no violations of R01–R10 in the reviewed production source at
baseline `163c921`. Not re-derived in this survey.

**Layering: yes.** `src/domain`, `src/application` and `src/infrastructure`,
with `src/infrastructure/http/**` treated as presentation for R03, R04 and
R09 although it sits physically under infrastructure.

| Rule | Count |
|---|---|
| R01 | 0 |
| R02 | 0 |
| R03 | 0 |
| R05 | 0 |
| R06 | 0 |

Framework decorators in domain: none. ORM types in domain or application:
none; `pg` is confined to `postgres-task-repository.ts`.

---

## All eight projects

| project | layered | R01 | R02 | R03 | R05 | R06 | tests without external services | tokens |
|---|---|---|---|---|---|---|---|---|
| reference-architecture-node | yes | 0 | 0 | 0 | 0 | 0 | yes (58) | 5,260 |
| typescript-clean-architecture | yes | 0 | 0 | 0 | 9 | 0 | no | 40,458 |
| nestjs-cqrs-clean-arch-example | yes | 0 | 0 | 0 | 11+ | 5 | yes (33) | 27,061 |
| domain-driven-hexagon | partly | 0 | 4 | 0 | 1 / 8 | 3 | no | 20,949 |
| typescript-microservice-template | yes | 0 | 0 | 0 | 1 | 0 | no | 15,445 |
| nestjs-clean-boilerplate | partly | 2 | 0 | 0 | 0 / 3 | 3 | yes (13) | 10,129 |
| nestjs-clean-architecture-boilerplate-rezawr | no | 1 | 0 | 0 | 2 | 0 / 1 | yes (1) | 6,154 |
| nestjs-clean-architecture-boilerplate | partly | 0 | 0 | 2 | 0 | 0 | yes (21) | 3,866 |

Footnotes:

- `a / b` is `direct / reachable` under the counting convention above.
- nestjs-cqrs-clean-arch-example R05 is 11 direct domain imports plus the
  `@common/errors` chain. Counted as dependency-cruiser sees it — with
  `src/common/errors` classified as domain — the figure is 21 edges, because
  each of the ten exception files contributes its own `@nestjs/common`
  import. See that project's baseline review for the reconciliation.
- nestjs-cqrs-clean-arch-example R01 is 0 only because
  `src/common/database/enum.ts` is classified by content as shared domain
  types. Classified by path it would be 1.
- Token counts are from `README.md`, measured with `scripts/measure_tokens.py`
  on `src/**/*.ts` excluding tests.
- "tests without external services" reflects the plain unit test command
  recorded in `scripts/projects.json`, not the project's full test suite.

## Observations

R05 and R06 counts track project size and framework entanglement, not
layering quality. typescript-clean-architecture is the best-separated
project here yet carries 9 R05 hits purely from validation decorators, while
rezawr has only 2 despite having no architecture at all.

The three projects with runnable tests, clean layering and low counts are
the three already baselined. The two largest remaining projects
(typescript-clean-architecture at 40,458 tokens, domain-driven-hexagon at
20,949) both need external services for their tests.
