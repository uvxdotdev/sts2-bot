# Save Backups

`sts2-save` creates timestamped backups of Slay the Spire 2 save data and restores a selected backup when explicitly confirmed.

Backups are written under `backups/saves/` by default. The `backups/` directory is ignored by git.

## Backup

Back up the active profile for the single Steam user under the default data root:

```sh
uv run sts2-save backup
```

Back up all normal and modded profile save folders:

```sh
uv run sts2-save backup --scope all-profiles
```

Back up every `.save` and `.run` file under the Steam user root:

```sh
uv run sts2-save backup --scope steam-root
```

If there are multiple Steam IDs under the data root, pass one explicitly:

```sh
uv run sts2-save backup --steam-id 76561198962798234
```

## List And Inspect

```sh
uv run sts2-save list
uv run sts2-save show 20260503-120000
```

Backup IDs are timestamps. Commands that accept a backup ID also accept a unique prefix.

## Restore

Always preview a restore first:

```sh
uv run sts2-save restore 20260503-120000 --dry-run
```

Then restore with confirmation:

```sh
uv run sts2-save restore 20260503-120000 --yes
```

Restore writes files back into the Slay the Spire 2 data directory. By default it first creates another timestamped `-pre-restore` backup of files that would be overwritten.
