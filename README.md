# Build your own MIUI / HyperOS home-screen widget

A practical, no-root guide to creating a custom **MAML widget** and importing it
into the MIUI / HyperOS home screen by editing a **System launcher backup** and
restoring it on the phone.

> Unofficial community guide. Not affiliated with Xiaomi. The backup format is
> undocumented and can change between MIUI / HyperOS versions, so always work on
> a copy and keep your original backup untouched as a fallback.

## How it works

```text
Phone backup (System launcher only)
        │
        ▼
backup.zip ──► System launcher(com.miui.home).bak   (header + tar archive)
           └─► descript.xml                        (backup metadata / sizes)
        │
        ▼  edit on a computer
  • add or replace a MAML widget bundle inside the tar
  • point a launcher database row at that bundle
  • fix the size fields in descript.xml
        │
        ▼
Copy the two files into MIUI/backup/AllBackup/<new-folder>/ on the phone
        │
        ▼
Settings → Backup & restore → restore "System launcher"
        │
        ▼
Your widget appears on the home screen
```

## Safety and privacy first

- **Never publish your own backup zip.** It contains your home-screen layout,
  installed-app information and launcher settings. Publish the guide, example
  manifests and tools — not a personal backup.
- Keep the **original backup** exactly as the phone made it. Every experiment
  starts from a copy, and the original is how you undo a bad restore.
- Restoring a launcher backup **replaces your current home-screen layout**.
  Make a fresh backup of the layout you like before restoring an edited one.
- Change one thing at a time and test on the phone after each change.

## What you need

- A Xiaomi / Redmi / POCO phone running MIUI or HyperOS with the stock
  System launcher (`com.miui.home`).
- A computer with Python 3 (only the standard library is required for the
  inspector in this repo).
- Basic XML and SQLite familiarity. No root, no unlocked bootloader.

## Step 1 — Back up only the System launcher

1. On the phone, open **Settings** and search for **Backup & restore**.
2. Choose the local / mobile-device backup option and create a new backup.
3. Select **System launcher** only (deselect everything else) and start it.
4. The backup lands in internal storage under:

   ```text
   MIUI/backup/AllBackup/<backup-folder>/
   ```

5. Copy that whole folder to your computer. For a launcher-only backup it
   normally contains exactly two files:

   ```text
   System launcher(com.miui.home).bak
   descript.xml
   ```

6. Zip those two files together if you want a single archive to work with, and
   keep a second, untouched copy as your fallback.

## Step 2 — Inspect the backup before touching it

```bash
python3 tools/inspect_backup.py my-launcher-backup.zip
```

The inspector is read-only. It reports the zip contents, where the tar archive
starts inside the `.bak`, the widget bundles it finds, the placed-widget rows in
both launcher databases, and whether the size fields in `descript.xml` agree
with the actual package.

### Anatomy of the backup

| Piece | What it is |
|---|---|
| `descript.xml` | Backup metadata: device/version info and the package size fields that must be updated after editing. |
| `.bak` header | A few text lines at the start of the `.bak` file. Preserve them byte-for-byte. |
| `.bak` tar archive | Everything after the header: a tar of `apps/com.miui.home/…` with launcher databases, shared preferences and widget bundles. |
| `d_db/launcher4x6.db` | Classic-mode home-screen database (SQLite). |
| `d_db/drawer/launcher4x6.db` | Drawer-mode home-screen database (SQLite). |
| `d_f/maml/res/0/<uuid>/100/<uuid>/` | One MAML widget bundle: `meta.json`, `description.xml`, preview images and the widget package file (for example `widget_2x1`). |
| `d_sp/launcher_sharedpreference.xml` | Launcher preferences, including `miui_maml_id_factor`. |

Paths above are relative to `apps/com.miui.home/` inside the tar. Database file
names can vary with grid size and version — list the tar and use what your own
backup actually contains.

## Step 3 — Design the widget (MAML)

A widget bundle looks like this:

```text
<uuid>/
└── 100/
    └── <uuid>/
        ├── meta.json            title, author, id, versionCode, …
        ├── description.xml      title / description shown by the picker
        ├── widget_2x1           a zip containing manifest.xml + image assets
        └── preview/
            ├── widget_2x1.png
            └── widget_2x1_dark.png
```

The widget package file (`widget_2x1`, `widget_2x2`, `widget_4x2`, …) is itself
a zip. Inside it, `manifest.xml` describes the widget in Xiaomi's MAML language
and every other file is an asset (usually PNGs) the manifest references by name.

A minimal 2×1 clock manifest is in
[`examples/hello-clock-2x1/manifest.xml`](examples/hello-clock-2x1/manifest.xml),
with matching `meta.json` and `description.xml` templates beside it.

Design lessons that save a lot of trial and error:

- **Scale with the real cell.** Define
  `<Var name="x" expression="#view_width/440"/>` and
  `<Var name="y" expression="#view_height/140"/>` (for a 440×140 design space)
  and position everything through `#x` / `#y`. The rendered cell is usually
  wider relative to its height than the design space, so `#x` and `#y` differ:
  centre content on `#view_height/2`, anchor right-side items to
  `#view_width`, and use a `min(...)` unit for square things like icons and
  album art so they are not stretched.
- **Static text as images.** A theme can replace the system font, and embedding
  a font file in the bundle does not reliably bypass it. If a label must look
  exactly right, render it to a transparent PNG and place the image. Dynamic
  text (song titles, lyrics) still follows the theme font.
- **Music widgets:** use `autoShow="false"` with `visibility="true"` for a
  home-screen music control that must always be visible. `autoShow="true"` is
  lockscreen behaviour and hides the widget when nothing is playing. Map player
  package names to friendly names instead of showing raw package names.
- **Tap targets** are `<Button>` elements containing an `<IntentCommand>`, for
  example opening an app by package name.
- Give every changed bundle a **new UUID** (same format and length as the one
  it replaces). The launcher caches by id; reusing an id can show the old design.

The safest way to create `meta.json` / `description.xml` for a new widget is to
copy them from an existing bundle of the same size in your own backup and edit
the `id`, `title`, `desc`, author and version fields.

## Step 4 — Put the widget into the backup

There are two routes. Replacing is much safer; adding is more flexible.

### Route A: replace a widget that is already placed (recommended first)

1. Place any stock MAML widget of the size you want on the home screen, then
   make a fresh launcher backup. That gives you a database row and a bundle to
   take over.
2. Build your bundle under a new UUID, cloning the old bundle's structure:
   same folder layout, your new `manifest.xml` + assets inside the
   `widget_<size>` zip, updated `meta.json` (`id` = new UUID), updated
   `description.xml`, and preview images.
3. In **both** launcher databases, repoint the placed row:

   ```sql
   UPDATE favorites
   SET uri = '/data/user_de/0/com.miui.home/files/maml/res/0/<new-uuid>/100/<new-uuid>/widget_2x1',
       product_id = '<new-uuid>'
   WHERE product_id = '<old-uuid>';
   ```

   A widget placed in both Classic and Drawer mode has a row in each database;
   update both or the two modes will disagree.
4. Replace the old bundle's files in the tar with the new bundle (or add the new
   bundle and remove the old one). Keep everything else byte-identical.

Because the UUID length does not change, the databases keep their original size,
which is the behaviour observed to restore most reliably.

### Route B: add a brand-new placed widget

1. Add the bundle to the tar as above.
2. In the database for the mode you use, clone an existing MAML widget row of
   the same span (`itemType = 19`) and change only:
   - `_id` — a fresh value above the current maximum,
   - `title` / `label` — your widget's name,
   - `screen`, `cellX`, `cellY`, `spanX`, `spanY` — a free rectangle of cells
     (check for overlaps with existing items on that screen),
   - `appWidgetId` — a fresh value above the current maximum,
   - `uri` and `product_id` — your bundle, as in Route A.
   Copying a real row keeps fields like `intent`, `container` (`-100` for the
   home screen) and `itemFlags` correct for your launcher version.
3. Bump `miui_maml_id_factor` in
   `d_sp/launcher_sharedpreference.xml` so the launcher's id counter stays ahead
   of the `appWidgetId` you allocated.
4. Repeat in the other mode's database if you want the widget there too, with
   its own row (the same bundle can be referenced from both).

## Step 5 — Repack correctly

Most failed restores are packaging mistakes, not widget mistakes:

- Keep the `.bak` **header lines byte-for-byte** and rebuild only the tar after
  them. (In observed backups the tar starts after the ninth newline — verify
  with the inspector instead of assuming.)
- The tar must stay **512-byte aligned** and end with **1024 zero bytes**.
  Long paths need ustar prefix or pax headers; preserve the raw blocks of every
  entry you did not change.
- Update the size fields in `descript.xml` by the same delta as the tar size
  change: `pkgSize`, `completedSize`, `transingTotalSize` (these equal
  `len(tar) - 1024` in observed backups) and `bakFileSize`.
- The final zip contains exactly the `.bak` and `descript.xml`.
- Databases must pass `PRAGMA integrity_check`, and every placed widget row's
  `product_id` must have a matching bundle in the tar with `meta.json`,
  `description.xml`, previews and the widget package file.

Run the inspector again on the finished zip and read its checks before going
near the phone.

## Step 6 — Import it on the phone

1. Create a **new folder** in `MIUI/backup/AllBackup/` on the phone, for example
   `MIUI/backup/AllBackup/my-widget-v1/`.
2. Copy the two files — `System launcher(com.miui.home).bak` and
   `descript.xml` — into that folder. Extract them; do not leave a zip inside.
3. Open **Settings**, search **Backup & restore**, open the local restore list
   and pick your new backup.
4. Restore **System launcher** only and confirm. The launcher restarts and your
   layout, including the new widget, appears.
5. Check the widget in both Classic and Drawer mode if you edited both, tap it
   to verify its intent, and take screenshots of each state (idle / active).
6. If anything is wrong, restore your original untouched backup the same way.

If the backup does not appear in the restore list, the usual causes are: files
still zipped, wrong folder, a renamed `.bak`, or size fields in `descript.xml`
that no longer match the package.

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Backup not listed for restore | Zip not extracted, wrong `AllBackup` folder, or `descript.xml` sizes wrong. |
| Restore fails or layout unchanged | Tar not 512-aligned, header altered, database integrity broken, or a placed row points at a missing bundle. |
| Widget shows the old design | Bundle id reused; give the changed bundle a new UUID and repoint the rows. |
| Widget missing in one mode | Only one of the Classic / Drawer databases was updated. |
| Music widget disappears when idle | `autoShow="true"`; use `autoShow="false"` + `visibility="true"` on the home screen. |
| Text renders in the theme's font | Embedded fonts do not bypass a theme font; render static text as PNG assets. |
| Icons / album art stretched or off-centre | `#x` ≠ `#y`; use a `min(...)` unit for square elements and centre on `#view_height/2`. |
| Removed widgets gone from the picker | Expected after cleaning unplaced bundles out of a backup; restore the fuller backup to get them back. |

## Cleaning a backup (optional, careful)

Backups accumulate unplaced widget bundles, caches and analytics files. Removing
them shrinks the zip a lot, but only remove what you can prove is unused:
cross-check every bundle UUID against placed rows in both databases, shared
preferences and MAML configs, keep anything restore-critical or unclear, and
write down what you removed. Removed widgets will not appear in the widget
picker from the cleaned backup.

## Repository layout

```text
README.md                          this guide
tools/inspect_backup.py            read-only backup inspector / verifier
examples/hello-clock-2x1/          minimal 2x1 MAML widget templates
docs/checklist.md                  pre-restore verification checklist
```

## Contributing

Corrections for other MIUI / HyperOS versions are welcome — please include your
launcher version and what differed. Never attach a personal backup zip to an
issue; describe the structure instead.

## License

[MIT](LICENSE) — reuse the guide and tools with credit.

## Disclaimer

This guide describes an undocumented format for educational purposes. Editing a
backup and restoring it is done at your own risk; keep an untouched original so
you can always go back. MIUI, HyperOS and MAML are trademarks of their owners.
