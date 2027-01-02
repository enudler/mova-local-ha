# Dreame X50 Ultra, fully local: what this fork's owner did

A field report from one home: a Dreame X50 Ultra (`dreame.vacuum.r9538h`, region sg, firmware 4.3.9_3603)
taken off the vendor cloud and run from Home Assistant OS with this add-on (0.3.25). Addresses, keys, the PIN,
the floor plan and vendor pictures are deliberately not in this repo.

## 1. Robot to add-on

- Install the add-on, `vendor: dreame`, `region: sg`, the robot's model, MAC and IP, an MQTT broker for discovery.
- TLS pair the robot accepts in `/ssl/mova_local/` (the robot checks neither dates nor host name).
- DNS rewrites (AdGuard) of the robot's two broker names (`10000.mt.<region>.iot.dreame.tech`,
  `dreame-<region>.iot.dreame.tech`) to the Home Assistant host. The robot must look the names up again:
  rebooting the Wi-Fi did it.
- Remove the old cloud integration first, or its entity ids block MQTT discovery.

Not done: an airtight internet block. The robot can still reach other vendor names and fixed IPs.

## 2. Map

The add-on draws only the robot's saved map (upload `/9`), and the robot did not send it after cleans or
add-on restarts. A robot power-cycle fixed it: about a minute after boot the map arrived with all rooms.
Power-cycle it **on the dock**: after one off the dock it wandered 25 minutes before it found home.

Take a map-vault backup (`POST /api/mapvault/backup`) right after mapping or room edits (and before add-on
upgrades). If the robot ever mis-localizes mid-clean and overwrites its saved map with a shifted/rotated
copy, a pinned vault archive lets you restore the good map in one step instead of remapping from scratch.

## 3. Rooms and zones without the vendor app

- `vacuum.send_command` `clean_segment` `{"segments":[ids],"repeats":1}` cleans rooms.
- `clean_zone` `{"zones":[[x0,y0,x1,y1]],"repeats":1}` cleans a rectangle (each side over 100 mm).
- `goto` `{"x":..,"y":..}` drives to a point and stops there. It does not return to the dock.
- Dashboard: this repo's `mova-glass-card`, plus PiotrMachowski's `xiaomi-vacuum-map-card`
  (`vacuum_platform: send_command`) for drag-a-rectangle zones.

## 4. Video

- Near-live (HLS, 10 to 25 s late) worked once `camera_pin` was set.
- Real time: this robot's video licence is already `tx`, so no licence switch. Give the add-on the robot's own
  `tx_product_key` / `tx_device_name` / `tx_device_secret` (from the licence backup), `hub: true`, and rewrite
  `<product key>.ap-bangkok.iothub.tencentdevices.com` and the three STUN names to the host. The robot's video
  SDK only moved to the hub after a power-cycle. `hub_gateway` stayed `off`.
- Home Assistant camera: a Generic Camera with `http://127.0.0.1:8099/api/live/rt.flv` (loopback is allowed;
  the Supervisor bridge address was refused here).
- Near-live and real time exclude each other: any dashboard showing the near-live camera makes real time answer 409.
- Talk on this Dreame is in the official add-on since 0.3.22. It needs `docs/ha/mova_drive_audio.yaml` and a browser on the https address.

## 5. Changes on the `x50-local` branch

- **Live map uploads** (`mova_local/uploads.py`): mid-clean this robot can stop the 6.1 pushes and upload every
  live frame, including P-frames, about once every 3 s. The official add-on keeps only an uploaded I-frame, so
  the position then updates about once a minute. This branch keeps the uploaded P-frames too.
- **Job path** (`mova_local/gallery.py`): `GET /api/gallery/history_path?n=<n>` returns `{time, tr}` from the
  robot's own record of job n (newest first). `tr` is the whole path in robot mm: `W<x>,<y>` starts a stroke at
  an absolute point, `L<dx>,<dy>` steps from the previous point (about 5 cm apart). The official
  `GET /api/map/path?track=` serves the same clean thinned to 1500 points.
- **Card** (`card/mova-glass-card.js`), a personal variant of 0.1.35:
  - station picture loaded from two files next to the card, `x50-black-docked.png` and `x50-black-away.png`
    (supply your own; the vendor's product pictures are not redistributed here);
  - clean and dirty water tanks hidden (the station is plumbed), detergent and dust bag as chips;
  - a Go to button on the map: tap a spot, then Go here, which sends `goto`;
  - drag-to-move for a drawn zone rectangle (`_zoneHit`, `_clampZone`);
  - auto-rotation threshold kept at `fit(true) > fit(false) * 1.3` (guarded by `tests/test_card_map.py`) so
    near-square floor plans stay upright instead of turning 90° on wide viewports.

## 6. Home Assistant notes

- A cleaning report should wait for `sensor.<p>_task_status` = `completed` and require
  `sensor.<p>_cleaned_area` > 0 (the area resets about 75 s after `completed`), or zone drives send reports too.
  `vacuum.<p>` has no rooms attribute: track `sensor.<p>_current_room` during the job.
- Apple Home: the HomeKit bridge cannot show vacuum rooms. Per-room `input_boolean`s plus a start script,
  bridged as switches, do the job.
- Light and dark: the card follows Home Assistant's mode (day scene in light mode) unless its config pins
  `theme: day` or `theme: evening`. A dashboard skin that forces dark colours around the card should switch off
  in light mode as well.
- The official card already has a compact layout for an unfolded foldable. The older personal `row` layout is not carried forward.
