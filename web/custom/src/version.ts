import { version } from '../package.json'

/** Plugin version. package.json carries no `v` prefix; it is added here to
    match metadata.yaml / core/constants.py. All three are kept in sync by
    scripts/bump_version.py. */
export const PLUGIN_VERSION = `v${version}`
