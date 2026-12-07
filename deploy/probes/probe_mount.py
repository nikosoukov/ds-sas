import os
try:
    import notebookutils
    print("have notebookutils")
    ctx = dict(notebookutils.runtime.context)
    print({k: ctx.get(k) for k in ("defaultLakehouseId", "defaultLakehouseWorkspaceId", "currentWorkspaceId", "defaultLakehouseName")})
    uri = f"abfss://{ctx['defaultLakehouseWorkspaceId']}@onelake.dfs.fabric.microsoft.com/{ctx['defaultLakehouseId']}"
    print(notebookutils.fs.mount(uri, "/osfi_lh"))
    print(notebookutils.fs.getMountPath("/osfi_lh"))
except Exception as e:
    print("ERR", type(e).__name__, e)
