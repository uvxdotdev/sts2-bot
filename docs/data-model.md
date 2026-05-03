# Data Model

`sts2-analyze` builds five normalized tables from historical run JSON.

## runs

One row per run.

Important columns:

- `run_id`: filename stem from the `*.run` file.
- `file`: source path.
- `modified`: filesystem modification time.
- `build_id`
- `schema_version`
- `game_mode`
- `player_count`
- `character`
- `ascension`
- `win`
- `abandoned`
- `run_time_seconds`
- `seed`
- `acts`
- `floors_seen`
- `deck_size`
- `relic_count`
- `potion_count`
- `total_damage`
- `final_hp`
- `final_max_hp`
- `final_gold`
- `killed_by_encounter`
- `killed_by_event`

## floors

One row per floor/map point.

Important columns:

- `run_id`
- `floor`
- `act`
- `character`
- `ascension`
- `win`
- `map_point_type`
- `room_type`
- `model_id`
- `monster_ids`
- `turns_taken`
- `current_hp`
- `max_hp`
- `damage_taken`
- `hp_healed`
- `current_gold`
- `gold_gained`
- `gold_spent`
- `cards_gained`
- `relics_picked`
- `potions_picked`
- `potions_used`

Act is inferred from the top-level nesting of `map_point_history`. Nested arrays correspond to act groups.

## relics

One row per final relic in a run.

Important columns:

- `run_id`
- `character`
- `relic`
- `floor_added`
- `win`

## cards

One row per final deck card in a run.

Important columns:

- `run_id`
- `character`
- `card`
- `floor_added`
- `upgrade_level`
- `win`

## potions

One row per final potion in a run.

Important columns:

- `run_id`
- `character`
- `potion`
- `win`

## Identifier Cleanup

Game identifiers such as `CHARACTER.IRONCLAD` and `RELIC.GORGET` are displayed as `IRONCLAD` and `GORGET`. The original source JSON remains untouched.

