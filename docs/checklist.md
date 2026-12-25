# Pre-restore verification checklist

Run through this before restoring an edited launcher backup. The inspector
(`tools/inspect_backup.py`) automates most of it.

## Package

- [ ] Zip contains exactly `System launcher(com.miui.home).bak` and `descript.xml`
- [ ] Zip test is clean (no corrupt entries)
- [ ] `.bak` header lines are byte-identical to the original backup
- [ ] Tar after the header is 512-byte aligned and ends with 1024 zero bytes
- [ ] `pkgSize` / `completedSize` / `transingTotalSize` in `descript.xml`
      equal `len(tar) - 1024`; `bakFileSize` adjusted by the same delta

## Databases

- [ ] Classic and Drawer databases both pass `PRAGMA integrity_check`
- [ ] Every placed MAML row (`itemType = 19`) points at a bundle that exists
      in the tar, in both databases
- [ ] New rows: fresh `_id` and `appWidgetId` above the current maxima,
      no cell overlaps on their screen
- [ ] `miui_maml_id_factor` bumped past any newly allocated `appWidgetId`

## Bundles

- [ ] Changed bundles have a new UUID; `meta.json` `id` matches the folder name
- [ ] Each bundle has `meta.json`, `description.xml`, preview images and the
      `widget_<size>` package
- [ ] `manifest.xml` is well-formed XML and every asset it references exists
      in the widget package (including names built by expressions)

## On the phone

- [ ] Original untouched backup kept as fallback, on the phone and computer
- [ ] Edited files extracted into a new `MIUI/backup/AllBackup/<folder>/`
- [ ] After restore: widget visible in Classic and Drawer mode, tap intent
      works, idle and active states screenshotted
