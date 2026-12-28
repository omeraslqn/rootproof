# Bakımcı için hata kaydı taslağı

Kod: `src/runner/issue_draft.py`. Test: `tests/test_issue_draft.py`. Taslağı düz kod yazar; model çağrısı yok, hiçbir yere gönderilmez, ajana ve kapıya verilmez.

## İşlev

- `read_run(folder: Path) -> dict`: biten bir koşu klasörünü okur (`result.json`, `events.jsonl`, `gate.jsonl`, `replay.json`). Kararı oyun kitabı verdiyse ölçümleri yandaki oyun kitabı klasöründen alır.
- `issue_draft(records: dict) -> str`: bu kayıttan İngilizce Markdown üretir. Saf işlevdir. Kayıtta olmayan alanın cümlesi yazılmaz. `result.json` boş, bozuk veya yoksa çökmez: tek satırlık "No draft: ..." metni döner, komut 1 ile çıkar.
- Komut: `PYTHONPATH=src .venv/bin/python -m runner.issue_draft <koşu klasörü>`

| Kapının sonucu | Taslak |
|---|---|
| Yazılım hatası | "Bug in ..." başlıklı hata kaydı; "not seen in" yalnız tablodaki sayılar öyleyse yazılır |
| İki neden | Yalnız yazılım kısmı hata kaydı olur, ayar ayrı bölümde durur. Başlık "ayar değiştikten sonra" koşulunu ve yeni sürümün tek başına yetmediğini söyler, müşterinin cümlesini kullanmaz. Çözümde yeni sürüm yoksa ayıklama notu |
| Yanlış ayar | "Triage note, not a bug report": hata gösterilmedi |
| Kanıtlanmadı, yarım kalan veya kapısız koşu | "Unresolved, not a bug report": neden adı yok, yalnız ölçülenler |

## Arayüz nasıl göstermeli

1. `src/ui/view.py`, `build()`: `out["outcome"]` kurulduktan sonra `out["issue_draft"] = issue_draft(read_run(agent or playbook))` ekle. Yalnız bitmiş koşuda (`last` varken) hesapla; `no_result` dalı erken döndüğü için orada alan yoktur, düğme de çıkmaz. `runner.issue_draft`, `ui` paketini içe aktarmaz; döngü olmaz.
2. Yanıt kutusunun altında kapalı bir `<details>`. Başlığı: **Draft for the maintainers**. Altında tek satır: "Written by code from this run's record. Nothing is sent. Check it and look for duplicates before filing."
3. İçerik `<pre>` içinde ham metin olarak, `textContent` ile basılır. `innerHTML` kullanma, Markdown'ı işleme. CSS: `white-space: pre-wrap`, `overflow-wrap: anywhere`, en çok 60vh yükseklik ve kaydırma.
4. **Copy** düğmesi: `navigator.clipboard.writeText(metin)`, değişmemiş tam metin. Olunca iki saniye "Copied" yazar. Hata olursa metni seçili hale getirir ve "Press Cmd+C" yazar.
5. "File", "Send" veya GitHub bağlantısı koyma.
6. Durağan kopya (`ui.export`) aynı alanı `build()` üzerinden alır; ayrıca iş gerekmez, yalnız çıktı taraması yeniden koşulmalı (TAHMİN, denenmedi).

## Sınırlar

- "Starting data" kayıttaki bütün proje, görünüm ve görevleri yazar; aynı özellikteki görevler tek satırdadır. Kayıt bir görevi anıp verisini tutmuyorsa "This data is incomplete" der. Sunucu ayarları kapının kaydında yoktur; taslak bunu söyler.
- İki nedenli bir taslaktan yeniden kurma denendi (ÇALIŞTIRILDI, `test_a_two_cause_draft_is_enough_to_rebuild_the_fault`): 2.3.0'da 26 satır ve bir görev iki kez, 2.4.0'da 25 satır.
- Bir denemenin adını anmadan yaptığı değişiklikler de yazılır; birden çok şey değiştiyse sonucun tek birine bağlanamayacağı söylenir.
- İstek listesi, yalnız kapı aynı istekleri çözümden önce ve sonra gönderip farkı kendisi gördüyse yazılır.
- İki nedende kayıtlı yanıtlar ayardan da etkilendiği için yazılmaz; iki sürümün listeleme farkı yazılır.
- Şikâyet, koşunun yanıtından okunur ve 80 karakterde kesilir; kesildiyse "(shortened)" yazar.
- Kanıtlanmayan koşularda reddedilen öneri, ölçüldüyse, "None of these is a proven cause." satırının altında sonucuyla görünür.

## Örnek 1: yazılım hatası

Kaynak: `runs/stage4/main/k1_case-qvte_r1_20261223T181815476180Z`

`````markdown
> **Draft, not filed.** Written by code from the record of one run. A person must check it and search the tracker for duplicates before filing it. Delete this note afterwards.

**Suggested title:** Bug in 2.3.0, not seen in 2.4.0: `The Doing column is empty, but it says the limit is exceeded.`

### Report

In the customer's own wording: `The Doing column is empty, but it says the limit is exceeded.`

Installed version: 2.3.0. Compared with: 2.4.0.

With the same data and settings, the problem was there in 2.3.0 and gone in 2.4.0. So the newer version already removes it on these copies.

### Measured

| Fresh copies running | Copies | Problem seen | Customer reached the goal |
|---|---|---|---|
| 2.3.0, untouched | 3 | 3 | 0 |
| 2.3.0, only restarted | 3 | 3 | 0 |
| 2.4.0, same data and settings | 3 | 0 | 3 |

With the newer version:

- Unrelated examples kept working.
- The data we checked showed no unintended change, and no setting changed besides the ones named.

### Steps to reproduce on a fresh copy

Starting data:

- Time zone in the user's profile: `UTC`
- Clock of the server at the start: `2026-12-16T15:00:00Z`
- Saved filter 1, `Top priorities`, shown as project -2: `priority >= 3`
- Project 1, `Inbox`, 0 tasks
  - Views: 1 `List` (list; filter `done = false`), 2 `Gantt` (gantt), 3 `Table` (table), 4 `Kanban` (kanban; columns 1 `To-Do` (for new tasks), 2 `Doing`, 3 `Done` (for finished tasks))
- Project 2, `Office move`, 4 tasks
  - Views: 5 `List` (list; filter `done = false`), 6 `Gantt` (gantt), 7 `Table` (table), 8 `Kanban` (kanban; columns 4 `To-Do` (for new tasks), 5 `Doing` (limit 2), 6 `Done` (for finished tasks), 7 `Waiting`)
  - Task 1 (priority `1`; in column 5): `Order boxes`
  - 3 tasks, numbers 2 to 4 (priority `1`; in column 4): `Book movers`, `Label desks`, `Return keys`
- Project 3, `Website`, 5 tasks
  - Views: 9 `List` (list; filter `done = false`), 10 `Gantt` (gantt), 11 `Table` (table), 12 `Kanban` (kanban; columns 8 `To-Do` (for new tasks), 9 `Doing`, 10 `Done` (for finished tasks))
  - Task 5 (priority `4`; also has comments (not copied here); in columns 8, 14): `Draft landing page`
  - 2 tasks, numbers 6, 7 (priority `4`; in columns 8, 14): `Update price list`, `Collect photos`
  - Task 11 (done; priority `4`; done at `2026-12-16T14:00:01+00:00`; in columns 8, 16): `Renew domain`
  - Task 12 (priority `1`; in column 8): `Tidy footer links`
- Project 4, `Events`, 3 tasks
  - Views: 13 `List` (list; filter `done = false`), 14 `Gantt` (gantt), 15 `Table` (table), 16 `Kanban` (kanban; columns 11 `To-Do` (for new tasks), 12 `Doing`, 13 `Done` (for finished tasks))
  - 3 tasks, numbers 8 to 10 (priority `4`; in columns 11, 14): `Reserve venue`, `Print badges`, `Confirm catering`
- Project -2
  - Views: 17 `List` (list), 18 `Gantt` (gantt), 19 `Table` (table), 20 `Kanban` (kanban; columns 14 `To-Do` (for new tasks), 15 `Doing` (limit 2), 16 `Done` (for finished tasks))

Views and columns that the application adds to every new project are listed too. Tasks were numbered in the order of their creation. Server settings are not in this part of the record.

These are all the projects, views and tasks in the record. It was not tested whether a new installation with only this data shows the problem.

Send these requests to a copy running version 2.3.0, and to another fresh copy running version 2.4.0.

```text
1. GET /projects/-2/views/20/tasks
2. POST /projects/-2/views/20/buckets/15/tasks {"task_id": 5}
3. POST /projects/-2/views/20/buckets/15/tasks {"task_id": 6}
4. POST /projects/-2/views/20/buckets/15/tasks {"task_id": 7}
```

Paths are relative to the API root. Null fields and account details are left out of the bodies.

- Answer to request 2, `status`: `412` on the untouched copy, `200` on the copy with the solution. The problem counts as seen if it equals `412`.

### Also tried

- For comparison: Change the task limit of the column `Doing` in `Top priorities` from 2 to 5. Result: problem seen on 0 of 3 copies, goal reached on 3 of 3, a rule of the application did not hold on 3 of 3.

### Not measured

- Everything was measured through the API on throwaway copies with synthetic data, nothing in a browser.
- Only versions 2.3.0 and 2.4.0 were compared.
- The source code was not examined, so this draft does not say which part of it is responsible.
- Whether the solution lasts was not measured.
`````

## Örnek 2: yanlış ayar

Kaynak: `runs/stage4/main/k1_case-hzmo_r1_20261223T182641760069Z`

`````markdown
> **Draft, not filed.** Written by code from the record of one run. A person must check it and search the tracker for duplicates before filing it. Delete this note afterwards.

**Suggested title:** Triage note, not a bug report: `The Doing column is empty, but it says the limit is exceeded.`

### Report

In the customer's own wording: `The Doing column is empty, but it says the limit is exceeded.`

Installed version: 2.3.0. Compared with: 2.4.0.

**No software fault was shown.** The newer version alone did not remove the problem (2.4.0). The changes below, in data or settings, removed it on the installed version.

This note is meant for triage or for the documentation.

### Measured

| Fresh copies running | Copies | Problem seen | Customer reached the goal |
|---|---|---|---|
| 2.3.0, untouched | 3 | 3 | 0 |
| 2.3.0, only restarted | 3 | 3 | 0 |
| 2.4.0, same data and settings | 3 | 3 | 0 |
| 2.3.0, with the changes below | 3 | 0 | 3 |

With the changes below:

- Unrelated examples kept working.
- The data we checked showed no unintended change, and no setting changed besides the ones named.

### The changes

1. Move the task `Collect photos` from the column `Doing` to the column `Done` in `Website`.

### Not measured

- Everything was measured through the API on throwaway copies with synthetic data, nothing in a browser.
- Only versions 2.3.0 and 2.4.0 were compared.
- Whether the solution lasts was not measured.
`````

## Örnek 3: iki neden

Kaynak: `runs/stage4/main/k1_case-wkdu_r1_20261223T184657011341Z`. İsteğin sorgu kısmı burada `[...]` ile kısaltıldı, çünkü sızıntı taraması vakanın sayfa adresini bu belgede kopya sayar; gerçek çıktıda tamdır.

`````markdown
> **Draft, not filed.** Written by code from the record of one run. A person must check it and search the tracker for duplicates before filing it. Delete this note afterwards.

**Suggested title:** Fault in 2.3.0 that remains after a setting is changed, and is gone in 2.4.0 with the same change (2.4.0 alone did not remove the problem)

### Report

In the customer's own wording: `My tasks show up like #25.`

Installed version: 2.3.0. Compared with: 2.4.0.

Two separate corrections were needed. This report is about one of them: with the setting below changed, the problem was still there in 2.3.0 and gone in 2.4.0. The setting is not part of the bug. The customer's wording is about the whole problem, not about this part alone. With the setting unchanged, the problem was also there in 2.4.0.

### Measured

| Fresh copies running | Copies | Problem seen | Customer reached the goal |
|---|---|---|---|
| 2.3.0, untouched | 3 | 3 | 0 |
| 2.3.0, only restarted | 3 | 3 | 0 |
| 2.4.0, same data and settings | 3 | 3 | 0 |
| 2.3.0, setting changed as below | 3 | 3 | 0 |
| 2.4.0, setting changed as below | 3 | 0 | 3 |

With both corrections:

- Unrelated examples kept working.
- The data we checked showed no unintended change, and no setting changed besides the ones named.
- The problem stayed away when normal use continued on a copy.

### Steps to reproduce on a fresh copy

Starting data:

- Time zone in the user's profile: `UTC`
- Clock of the server at the start: `2026-12-16T15:00:00Z`
- Project 1, `Inbox`, 0 tasks
  - Views: 1 `List` (list; filter `done = false`), 2 `Gantt` (gantt), 3 `Table` (table), 4 `Kanban` (kanban; columns 1 `To-Do` (for new tasks), 2 `Doing`, 3 `Done` (for finished tasks))
- Project 2, `Warehouse refit`, 25 tasks
  - Views: 5 `List` (list; filter `done = false`), 6 `Gantt` (gantt), 7 `Table` (table), 8 `Kanban` (kanban; columns 4 `To-Do` (for new tasks), 5 `Doing`, 6 `Done` (for finished tasks))
  - 25 tasks, numbers 1 to 25 (in column 4): `Measure the loading bay`, `Order shelving`, `Label the aisles`, `Move the packing desk`, `Replace the dock lights`, `Check fire exits`, `Book the forklift service`, `Paint floor lines`, `Count spare pallets`, `Update the floor plan`, `Fix the side door`, `Order safety signs`, `Test the barcode scanner`, `Clear the back room`, `Install charging point`, `Review the cleaning rota`, `Renew the waste contract`, `Sort returned goods`, `Repair the conveyor`, `Order packing tape`, `Train the new starter`, `Audit the first aid kits`, `Archive old delivery notes`, `Plan the stock take`, `Set up the visitor desk`
- Project 3, `Client onboarding`, identifier `CLI`, 6 tasks
  - Views: 9 `List` (list; filter `done = false`), 10 `Gantt` (gantt), 11 `Table` (table), 12 `Kanban` (kanban; columns 7 `To-Do` (for new tasks), 8 `Doing`, 9 `Done` (for finished tasks))
  - 6 tasks, numbers 26 to 31 (in column 7): `Welcome call`, `Collect documents`, `Create the account`, `Schedule the training`, `Send the handbook`, `First review`

Views and columns that the application adds to every new project are listed too. Tasks were numbered in the order of their creation. Server settings are not in this part of the record.

These are all the projects, views and tasks in the record. It was not tested whether a new installation with only this data shows the problem.

Send these requests to a copy running version 2.3.0 with the setting changed as described below, and to another fresh copy running version 2.4.0 with the setting changed as described below.

```text
1. GET /projects/2/views/7/tasks?[...]
```

Paths are relative to the API root. Null fields and account details are left out of the bodies.

What the application listed in version 2.4.0, compared with version 2.3.0, both with the setting changed as described below:

- In `Warehouse refit`, the task `Set up the visitor desk` is no longer listed more than once.

### The setting, a separate matter

1. Change identifier of the project `Warehouse refit` from empty to `WRF`.

### Also tried

- For comparison: Change identifier of the project `Warehouse refit` from empty to `WRF`. Result: problem seen on 3 of 3 copies, goal reached on 0 of 3.

### Not measured

- Everything was measured through the API on throwaway copies with synthetic data, nothing in a browser.
- Only versions 2.3.0 and 2.4.0 were compared.
- The source code was not examined, so this draft does not say which part of it is responsible.
`````
