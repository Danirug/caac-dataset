// Layer mapping for nestjs-cqrs-clean-arch-example at baseline 4c889fc.
// See baseline-reports/nestjs-cqrs-clean-arch-example/baseline-review.md.
//
// src/common/database/enum.ts is classified by content as shared domain
// types: two plain string enums with no imports. It is the only file under
// src/common/database treated that way.
//
// src/common/errors is domain: the exceptions carry domain names and are
// used by domain aggregates. They extend NestJS HTTP exceptions, which is
// why they appear as pre-existing R05 violations.
//
// src/modules/user has no layers and is matched by none of these patterns.
// Note the directory spelling: infrastructure/respositories.

const SHARED_DOMAIN_TYPES = '^src/common/database/enum\\.ts$';

const DOMAIN =
  '^src/modules/[^/]+/domain/' +
  '|^src/common/errors/' +
  '|' + SHARED_DOMAIN_TYPES;

const APPLICATION =
  '^src/modules/[^/]+/application/' +
  '|^src/common/abstracts/';

const PRESENTATION =
  '^src/modules/[^/]+/interface/' +
  '|^src/common/decorators/' +
  '|^src/common/pipes/' +
  '|^src/common/validators/';

const INFRASTRUCTURE =
  '^src/modules/[^/]+/infrastructure/' +
  '|^src/common/database/' +
  '|^src/config/' +
  '|^src/core/' +
  '|^src/database/' +
  '|^libs/';

module.exports = {
  forbidden: [
    {
      name: 'R01-domain-no-infrastructure',
      severity: 'error',
      from: { path: DOMAIN },
      to: {
        path: INFRASTRUCTURE,
        pathNot: SHARED_DOMAIN_TYPES,
      },
    },
    {
      name: 'R02-domain-no-application',
      severity: 'error',
      from: { path: DOMAIN },
      to: { path: APPLICATION },
    },
    {
      name: 'R03-application-no-presentation',
      severity: 'error',
      from: { path: APPLICATION },
      to: { path: PRESENTATION },
    },
    {
      name: 'R05-domain-no-listed-frameworks',
      severity: 'error',
      from: { path: DOMAIN },
      to: {
        path: '(^|/)(node_modules/)?@nestjs/',
      },
    },
    {
      name: 'R06-inner-no-postgres-client',
      severity: 'error',
      from: { path: DOMAIN + '|' + APPLICATION },
      to: {
        path:
          '(^|/)(node_modules/)?@mikro-orm/' +
          '|^src/common/database/',
        pathNot: SHARED_DOMAIN_TYPES,
      },
    },
    {
      name: 'unresolved-imports',
      severity: 'error',
      from: {},
      to: { couldNotResolve: true },
    },
  ],

  options: {
    doNotFollow: {
      path: 'node_modules',
    },
    // Keep node_modules paths as node_modules/... rather than
    // resolving the workspace symlink to an absolute machine path,
    // so the known-violations file is portable.
    preserveSymlinks: true,
    tsPreCompilationDeps: true,
    tsConfig: {
      fileName: 'tsconfig.json',
    },
  },
};
