"""Keep the archived theme builder's snapshots self-contained."""
import re

PREFIXES = {b'agent.css': b'agent-base.css', b'cloud-workspace.css': b'cloud-workspace-base.css'}
SHARED = b'office-workspace-common.css'


def flatten_workspace_css(name, entry, read_fragment):
    """Inline only the two known app imports, in their original cascade order."""
    prefix = PREFIXES.get(name.encode('ascii'))
    if not prefix or not entry.startswith(b'@import "./' + prefix):
        return entry
    imports = re.match(
        rb'@import "\./' + re.escape(prefix) + rb'(\?v=[a-z0-9-]+)";\n'
        rb'@import "\./' + re.escape(SHARED) + rb'\1";',
        entry,
    )
    if not imports:
        raise ValueError('Expected the paired workspace CSS imports')
    suffix = imports.group(1).decode('ascii')
    return (read_fragment(prefix.decode('ascii') + suffix)
            + read_fragment(SHARED.decode('ascii') + suffix)
            + entry[imports.end():])
