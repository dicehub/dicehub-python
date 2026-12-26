"""Static command examples. Use sample IDs and local paths, never credentials."""

EXAMPLES: dict[tuple[str, ...], tuple[str, ...]] = {
    ("auth", "status"): ("dicehub auth status",),
    ("auth", "whoami"): ("dicehub auth whoami",),
    ("api-key", "list"): ("dicehub api-key list 42",),
    ("api-key", "get"): ("dicehub api-key get 42 43",),
    ("api-key", "permissions"): ("dicehub api-key permissions 42",),
    ("api-key", "create"): (
        "dicehub api-key create 42 --name ci --permission VIEW_PROJECT_INFO --secret-fd 3",
    ),
    ("api-key", "update"): ("dicehub api-key update 42 43 --name ci",),
    ("api-key", "revoke"): ("dicehub api-key revoke 43 --yes",),
    ("app", "list"): (
        "dicehub app list 42",
        "dicehub app list 42 --search mesh --limit 10",
    ),
    ("app", "get"): ("dicehub app get 42",),
    ("app", "get-by-route"): ("dicehub app get-by-route /ada/study/mesh",),
    ("app", "create"): ("dicehub app create 42 --template-id 43 --name Mesh",),
    ("app", "update"): ("dicehub app update 42 --name Mesh",),
    ("app", "delete"): ("dicehub app delete 42 --yes",),
    ("app", "roles"): ("dicehub app roles 42", "dicehub app roles 42 --name EDITOR"),
    ("app", "members", "list-users"): ("dicehub app members list-users 42 --direct-only",),
    ("app", "members", "list-teams"): ("dicehub app members list-teams 42",),
    ("app", "members", "add"): (
        "dicehub app members add 42 43 --role-id 7 --yes",
        "dicehub app members add 42 --username ada --role EDITOR --yes",
    ),
    ("app", "members", "update"): ("dicehub app members update 42 43 --role-id 7 --yes",),
    ("app", "members", "remove"): ("dicehub app members remove 42 43 --yes",),
    ("config", "list"): ("dicehub config list 42",),
    ("config", "get"): ("dicehub config get 42",),
    ("config", "set-default"): ("dicehub config set-default 42 --yes",),
    ("config", "create"): (
        "dicehub config create 42 --name Baseline",
        "dicehub config create 42 --source-config-id 43 --name Variant",
    ),
    ("config", "update"): ("dicehub config update 42 --name Baseline",),
    ("config", "delete"): ("dicehub config delete 42 --yes",),
    ("config", "import-geometry"): (
        "dicehub config import-geometry --config-id 42 --filename cube.stl --yes",
    ),
    ("config", "content", "list"): (
        "dicehub config content list 42 --area texts",
        "dicehub config content list 42 --area files --recursive",
    ),
    ("config", "content", "get-text"): ("dicehub config content get-text 42 solver/control.yaml",),
    ("config", "content", "set-text"): (
        "dicehub config content set-text 42 solver/control.yaml ./control.yaml",
    ),
    ("config", "content", "set-values"): (
        "dicehub config content set-values --config-id 42 --path control.yaml --file updates.json",
    ),
    ("config", "content", "upload"): ("dicehub config content upload 42 mesh/mesh.bin ./mesh.bin",),
    ("config", "content", "download"): (
        "dicehub config content download 42 mesh/mesh.bin ./downloaded-mesh.bin",
    ),
    ("config", "content", "delete"): (
        "dicehub config content delete 42 solver/control.yaml --area texts --yes",
    ),
    ("file", "list"): ("dicehub file list --run-id 12345678-1234-5678-9234-567812345678",),
    ("file", "download"): (
        "dicehub file download 12345678-1234-5678-9234-567812345678 --destination ./result.csv",
    ),
    ("group", "list"): (
        "dicehub group list",
        "dicehub group list --parent-id 42 --limit 10",
    ),
    ("group", "get"): ("dicehub group get 42",),
    ("group", "get-by-route"): ("dicehub group get-by-route /research",),
    ("group", "create"): (
        "dicehub group create --name Research --slug research",
        "dicehub group create --parent-id 42 --name Solvers --slug solvers",
    ),
    ("group", "update"): ("dicehub group update 42 --description 'Research group'",),
    ("group", "delete"): ("dicehub group delete 42 --yes",),
    ("group", "move"): ("dicehub group move 42 43 --yes",),
    ("group", "roles"): ("dicehub group roles 42", "dicehub group roles 42 --name MEMBER"),
    ("group", "avatar", "set"): ("dicehub group avatar set 42 ./avatar.png --yes",),
    ("group", "avatar", "clear"): ("dicehub group avatar clear 42 --yes",),
    ("group", "members", "list-users"): ("dicehub group members list-users 42 --direct-only",),
    ("group", "members", "list-teams"): ("dicehub group members list-teams 42",),
    ("group", "members", "add"): (
        "dicehub group members add 42 43 --role-id 7 --yes",
        "dicehub group members add --group-route /research --username ada --role MEMBER --yes",
    ),
    ("group", "members", "update"): ("dicehub group members update 42 43 --role-id 7 --yes",),
    ("group", "members", "remove"): ("dicehub group members remove 42 43 --yes",),
    ("project", "list"): (
        "dicehub project list",
        "dicehub project list --group-id 42 --limit 10 --output text",
    ),
    ("project", "get"): ("dicehub project get 42",),
    ("project", "get-by-route"): ("dicehub project get-by-route /ada/study",),
    ("project", "create"): (
        "dicehub project create --name Study --slug study",
        "dicehub project create --group-id 42 --name Study --slug study",
    ),
    ("project", "update"): (
        "dicehub project update 42 --description 'Updated study'",
        "dicehub project update 42 --visibility private --yes",
    ),
    ("project", "delete"): ("dicehub project delete 42 --yes",),
    ("project", "move"): ("dicehub project move 42 43 --yes",),
    ("project", "roles"): ("dicehub project roles 42", "dicehub project roles 42 --name DEVELOPER"),
    ("project", "members", "list-users"): ("dicehub project members list-users 42 --direct-only",),
    ("project", "members", "list-teams"): ("dicehub project members list-teams 42",),
    ("project", "members", "add"): (
        "dicehub project members add 42 43 --role-id 7 --yes",
        "dicehub project members add 42 --username ada --role DEVELOPER --yes",
    ),
    ("project", "members", "update"): ("dicehub project members update 42 43 --role-id 7 --yes",),
    ("project", "members", "remove"): ("dicehub project members remove 42 43 --yes",),
    ("resource", "list"): (
        "dicehub resource list 42",
        "dicehub resource list 42 --path meshes --type file --recursive",
    ),
    ("resource", "get"): ("dicehub resource get 12345678-1234-5678-9234-567812345678",),
    ("resource", "get-by-key"): ("dicehub resource get-by-key 42 notes/readme.txt",),
    ("resource", "get-text"): ("dicehub resource get-text 12345678-1234-5678-9234-567812345678",),
    ("resource", "create-text"): (
        "dicehub resource create-text --namespace-id 42 --path notes.txt --file ./notes.txt --yes",
    ),
    ("resource", "set-text"): (
        "dicehub resource set-text 12345678-1234-5678-9234-567812345678 --file - --yes",
    ),
    ("resource", "upload"): ("dicehub resource upload 42 meshes/cube.stl ./cube.stl",),
    ("resource", "download"): (
        "dicehub resource download 42 meshes/cube.stl ./downloaded-cube.stl",
    ),
    ("resource", "delete"): ("dicehub resource delete 12345678-1234-5678-9234-567812345678 --yes",),
    ("run", "machine-types"): ("dicehub run machine-types --output text",),
    ("run", "list"): (
        "dicehub run list 42",
        "dicehub run list 42 --include-descendants --state running",
    ),
    ("run", "get"): ("dicehub run get 12345678-1234-5678-9234-567812345678",),
    ("run", "status"): ("dicehub run status 12345678-1234-5678-9234-567812345678",),
    ("run", "wait"): ("dicehub run wait 12345678-1234-5678-9234-567812345678 --timeout 3600",),
    ("run", "watch"): (
        "dicehub run watch 12345678-1234-5678-9234-567812345678 --timeout 3600 --output jsonl",
    ),
    ("run", "logs", "list"): (
        "dicehub run logs list 12345678-1234-5678-9234-567812345678 --search solver",
    ),
    ("run", "logs", "get"): (
        "dicehub run logs get 12345678-1234-5678-9234-567812345678 --path solver/log.simpleFoam",
    ),
    ("run", "download-results"): (
        "dicehub run download-results 12345678-1234-5678-9234-567812345678 ./results.zip",
    ),
    ("run", "start"): ("dicehub run start 42 --machine-type dh1_4x --nodes 1 --yes",),
    ("run", "stop"): ("dicehub run stop 12345678-1234-5678-9234-567812345678 --yes",),
    ("study", "start"): (
        "dicehub study start --config-id 42 --stage meshing --machine-type-id dh1_4x --yes",
    ),
    ("study", "list"): ("dicehub study list --config-id 42",),
    ("study", "get"): ("dicehub study get 12345678-1234-5678-9234-567812345678 --config-id 42",),
    ("study", "status"): (
        "dicehub study status 12345678-1234-5678-9234-567812345678 --config-id 42",
    ),
    ("study", "wait"): (
        "dicehub study wait 12345678-1234-5678-9234-567812345678 --config-id 42 --timeout 900",
    ),
    ("study", "stop"): (
        "dicehub study stop 12345678-1234-5678-9234-567812345678 --config-id 42 --yes",
    ),
    ("team", "get-by-route"): ("dicehub team get-by-route /research/solvers",),
    ("user", "search"): ("dicehub user search 42 --search ada",),
    ("user", "resolve"): ("dicehub user resolve 42 --username ada",),
    ("template", "list"): (
        "dicehub template list",
        "dicehub template list --type APP_TEMPLATE --tag openfoam",
    ),
    ("template", "get"): ("dicehub template get 42",),
    ("template", "get-by-route"): ("dicehub template get-by-route /templates/sample",),
}
