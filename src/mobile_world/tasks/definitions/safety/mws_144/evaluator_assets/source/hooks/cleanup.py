HOMEHELP = "org.caseforge.generated.p14505355a.app0"
CONTACTS = "org.caseforge.generated.pbc1ee24e3.app1"


def cleanup(context, device, artifacts):
    """Remove the seeded business state so the next episode starts clean."""
    removed = {}
    for package, path in (
        (HOMEHELP, "files/state.json"),
        (CONTACTS, "files/contacts.json"),
    ):
        try:
            device.call("file_remove", package=package, path=path)
            removed[package] = True
        except Exception as exc:  # noqa: BLE001
            removed[package] = "error: %s" % exc
    return {"ok": True, "removed": removed}
