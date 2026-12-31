# What differs from the original history

This history was rewritten to leave out internal working notes and to mask personal paths, names, account IDs and a few private remarks. Dates, order and messages of all commits are unchanged, and so is every other file. A commit that touched only files that were left out is still here and is empty.

Notes and raw records name commits by their old hash. The table at the end gives the new one. The author and committer of every commit now read `RootProof <noreply@rootproof.invalid>`. This page is the only commit that was added to the rewritten history. Later commits are ordinary ones: each brings over a newer state of the original with the same files left out and the same replacements. The copy was made with `scripts/make_public.py`, which holds the same list of files, except the notes marked "later" in the list below.

## Files left out

They are missing from every commit. They are internal working notes, or tools that need them, not raw records of the experiment. Raw records, failed runs, results, protocols and audits of the experiment stay. Some notes, older versions of the README and `CLAUDE.md` still name these files.

| File | What it is |
|---|---|
| `docs/DURUM.md` | status and to-do list between working sessions |
| `docs/PLAN.md` | the instructions the author gave the coding agents |
| `docs/teslim/` | drafts of the submission text and the video script |
| `docs/arastirma/kayit_adimlari.md` | notes on registering for the contest |
| `docs/arastirma/yarisma_kurallari.md` | notes on the contest rules and announcements |
| `docs/denetim/juri_degerlendirmesi.md` | an agent's guess at a jury score; names other teams |
| `docs/denetim/teslim_metni.md` | review of the submission drafts |
| `docs/denetim/video.md` | review of the video drafts |
| `docs/denetim/issue_gorusme.md` | review of internal drafts and of `src/runner/issue_draft.py` (later) |
| `docs/denetim/son_durum_opus.md` | review of the project as a whole, with open tasks (later) |
| `docs/denetim/astra_son.md` | audit of the project by GPT-6.3 Astra, with an estimate for the jury and open tasks (later) |
| `docs/denetim/astra_onarim.md` | review of the repairs after that audit, in `src/` and in the submission drafts (later) |
| `docs/denetim/readme_okur.md` | review of the README by a first-time reader (later) |
| `docs/denetim/son_metinler.md` | review of the README and the submission drafts (later) |
| `docs/denetim/canli_cekim.md` | review of the scripts that film the demo (later) |
| `docs/arastirma/parkurlar_28_aralik.md` | notes on the contest tracks (later) |
| `docs/arastirma/iyilestirme_*.md`, `docs/denetim/iyilestirme_*.md` | studies of what to improve before the submission, and their reviews (later); the counts are in `runs/audit_iyilestirme/` |
| `docs/denetim/juri_30_aralik.md` | an agent's guess at a jury score; names other teams (later) |
| `docs/denetim/metinler_30_aralik.md` | review of the README and the submission drafts (later) |
| `docs/denetim/arayuz_astra.md` | review of changes to the page (later) |
| `docs/denetim/cevrimdisi_sayfa.md` | review of the page in one file, and of the plan for the demo video (later) |
| `runs/audit_alk/word_counts.txt` | word counts of the submission form (later) |
| `docs/denetim/gemini_ikinci_plan.md` | check made before the second Gemini trial (later) |
| `docs/denetim/gemini_ikinci_sonuc.md`, `runs/audit_alk/gemini2/` | our own recount of the second Gemini trial (later); the raw records are in `runs/alk_env/dev.tar.xz` and `gemini.tar.xz` |
| `docs/denetim/metinler_31_aralik.md` | review of the README and the submission drafts (later) |
| `docs/denetim/son_video.md`, `docs/devir/son_video.md` | review and hand-over notes of the demo video (later) |
| `docs/devir/canli_cekim.md` | working notes on filming the demo (later) |
| `docs/devir/video.md` | working notes on the video |
| `docs/denetim/yayin.md` | review of this copy |
| `docs/devir/yayin.md` | working notes on this copy |
| `runs/audit_stage0/plan_compare.py` | compares docs/PLAN.md with a chat message |
| `runs/audit_stage0/plan_compare.txt` | output of plan_compare.py |
| `scripts/video/` | makes the demo video from a script in docs/teslim/; cannot run without it |

Notes that say the history still holds account IDs or local paths describe the original, not this copy.

## Replacements in files

| What | Now reads |
|---|---|
| address in the home network | `<masked-ip>` |
| home path | `/Users/user` |
| organization ID | `<masked-organization-id>` |
| private note | `<private note removed>` |
| project ID | `<masked-project-id>` |
| project version ID | `<masked-project-version-id>` |
| queue ID | `<masked-queue-id>` |
| temporary folder of the computer | `/var/folders/xx/user` |
| user ID | `<masked-user-id>` |
| user name | `user` |

Private notes are remarks on the author's computer and working hours. They were masked in: `docs/denetim/asama1_son.md`, `docs/denetim/asama2_kapi.md`, `docs/denetim/dondurma2_on_kontrol.md`, `docs/devir/arayuz.md`, `docs/yeni_dunyalar/DENETIM.md`.

Passages about the submission form, the talk, the demo video and the internal status file were cut from three audits and marked `<passage on internal drafts removed>`: `docs/denetim/alk_sonuc.md`, `docs/denetim/alk_surum2.md` and `docs/denetim/evals_bulut.md`.

Three archives were packed again: `runs/alk_env/dev.tar.xz` (a temporary folder in 6 error logs, the home path in 3 logs), `runs/audit_alk/v2/rounds.tar.xz` (the home path in 8 error logs) and `runs/audit_alk/v2/round4.tar.xz`. The last two also lost the owner's name and the Mac companion files (`._*`). Every other file in them is the same byte for byte.

## Checksums

When the history was rewritten, the replacements changed the bytes of 553 file versions; 519 files of its last commit were affected, 88 of them in the two main runs (`runs/stage4/main`, `runs/stageB/main`), all named `spans.jsonl`. No file under `src/` changed in any commit, so the code fingerprints in the run records still match. Later commits add more such files, mostly test logs.

No file quotes the full SHA-256 of a file that changed.

## Commits

The earlier freeze, which the notes call `dondurma-1`, is the commit with the old hash `df6657c`.

| Old | New | Tag |
|---|---|---|
| `0b1ddcc57f9057fce36b14c782b67d1663bdb44f` | `65c12dd9fb41ec56067fda33f9f3348aeaa0bb31` |  |
| `c92b3748afa6cc3480b47adafd5f900cdd051330` | `375991bcdac124fa70f607c885fc8e2219dbda2b` |  |
| `ab14cec650798c2498e273390eacccdd079f6731` | `3798e5fcbf6e52f77b398fa11de38e3d41240758` |  |
| `adbf5675c902e041b12ee6f1ec1484b8f4d8021f` | `02573e4b98b734c69bb68d472924e9c6a314dd6f` |  |
| `8bfd462faab079dc1f8a9fdb1c35ccce9e5e4d6a` | `b014260e4304eb312b002d4332ca375f92ccef9d` |  |
| `e4e7eefab6493ea18d6672f14750bd798f3cd5e6` | `49e2aad3c557f870592bd18581f2a23d0947aa5a` |  |
| `3a65cec8723807ca8c62b6fe5be421d827c092fd` | `64fb56323f166f69400c4948b7335d8f2b5a15f5` |  |
| `df6657cd4f3d2b784628a7b9db0f6a6a2a314952` | `c43a381466ef1c86929e95e2de722569a3ad7228` |  |
| `0a81300e0b13c9902074def06a609d29bc99cd75` | `61aa0f5298f0368dd5b181468ffe7becb7a767ae` |  |
| `3a91f6d8a6bff7de195a910ded073999c9c4d5af` | `276768d208d052a84957a0248247f8594a909fdc` |  |
| `e34e5078ce531684440545b6c78410ee463485fe` | `74bd3c7ad0970c88231a9a4787be4776e706f0dd` |  |
| `62fce0bf0d2e3e7a1bf57e242e2442a5c609a7ba` | `d35c8770395ea22005fc71988af1ef7dffcebf7d` |  |
| `89cf89b23b976bda11ea72efe670cf80b03d077c` | `b00c390f16c408f063b3e501c7beb37541dc5cb8` |  |
| `db3faeea320be0e5cab7aec979990f4a412243ca` | `86a52b5c572868f57c04855e7a58272b54dc5dca` |  |
| `0d131a64acd10a7f118bb0e072bfa205729039dd` | `5f41ae3f1ff31b1924746687f6a23ca223f03ea0` |  |
| `e7071eaf0e994c80136bc1608cdb76b1b7e3e77f` | `4776399a6f4a7ee5684949988cf3c31a5f845687` |  |
| `19b7a45ecc129d1819f800efdbd14e9a0ed9671c` | `dcefaad7f225f8f116f0cf544435911cd7daa2d5` |  |
| `0d47731a674e9cb6da0fd159190d110b95af11fa` | `ad26d815d1514cd4a4318f0d49a0189c292e78f2` |  |
| `cff7e8c3fa8e5458e43c5d0e956e1aae1fe0f46e` | `9ed0e45bf1f3491f7199d1b3d432134158122cbc` |  |
| `6a4dd9dbd2b33808817a35347e0d5671498031d1` | `1994a96f4ce1c386039570151a09560d26f75b25` |  |
| `b12cc8fdfd2172bf82cee28a646fdb5ebc28d094` | `bb0431010bc2099bd788f1625874fb99716d61d6` |  |
| `abec82f4524f6a504fbeee6d7a95f748c653c963` | `b332a77c51b86536ca00acd78fc0b1ef8f79a977` |  |
| `0d9416a71eb5380ada8fe5d002268cdf7d8c67de` | `b1d7525d4e97a45c7d8138194476aa954eaf3252` |  |
| `792d529c82d77793e705233a6b1b34377648ee40` | `defde35837c8d85680c3b2af5f562ed2d14d80e3` |  |
| `8ce30386402eec5132f30ab7e62e1a9fa247eaec` | `c5f5f7c1e80ef98539ed344b5ea4be2a4fb9e04c` |  |
| `64907bc2a728a7cfb4f6fb2c66da588c6fe5a9f9` | `4ce696df1e9d09f9bf66c559e40ebadc6eb2e211` |  |
| `56c51cd2854690dd3241236e39e5bc40b569a949` | `5f7b20249f8e1086b2e3c18d7d75081c32c82e0a` |  |
| `23fe3505b68fd0f652a95dfb4d92755d760769b6` | `9ae42ea46569059e8a08bd40f592818f7a20f493` |  |
| `d5ce9c18dccedd6d13b2311f54286e1571961343` | `118cadd4dcca2abf706b0ca0f390c070f0b41793` |  |
| `8acceba17af969976f548d4caa951d7492461f27` | `525c50baea056678b7167314fcff370a7c28c6ec` |  |
| `7cfbc03fa1ad96ff2a18526e184de1186e2370e4` | `1b8988aafea35d813bc2e3bc226df5be067b4320` |  |
| `8a129f626a3b26595e74733f9b658b6c02d1ab58` | `46bca809a8319e04cfd8c4a2fd54ff9b82a3cabb` |  |
| `d5bae3ba383d91ab0bfba99bbb8c648dbd0acdde` | `b844c95c2d20e520076afac11e26c623c8e015c5` |  |
| `1aaea27bd1ed54437525b656d40cf7ec71bb4600` | `712061f37d735e2af20112e9a99693c8a4f88d4c` |  |
| `4a895caba14bd87648474b9e3d8a48fa69404c9e` | `16f32a81b11ab4440ab4dc2bebe1f6617c7f593c` |  |
| `629bd86fa239f2846a5756fde7031ada6e456975` | `f338019f2410400fc350550b946c1178ef50ca94` |  |
| `bf73e330a2b7c3cd480c1920de14404be67b1dff` | `9bf3ee4b021281f29a68f9b77cf185c837264eda` |  |
| `8dddee49399c56a00a47a433a80a67398147708a` | `78247d927f300c7015849879cad417edba01ed1a` |  |
| `929181f9239539699eb5c82a3a22a7e9f345dc5c` | `e641d4d373269a51c23918105a34c4f645126d05` |  |
| `cfd75df0a66777b04d093f8659b19a051dc16a14` | `75dc86f8282bf19481692eadb28c3c939507545f` |  |
| `b9e11ed96050ed7fb02c3998e751b614473a7ff9` | `6b35868508a4b1082c4928654c0cef733af21680` |  |
| `c11a5a1bf53c5442da03358115acd626e7602d44` | `6039197736a86fcff53ea5e258a17a49785a835e` |  |
| `42d33bc3a57578229d0267b58c78a892d2db076d` | `db1ddd037c2e7116759bb27d3215a2b0c8fe8f28` |  |
| `bf2772cd2babb094c6b4ccb91e16608a313a05d2` | `fb70d864cd576fb43afafa597022f91b93cecf38` |  |
| `cd93672e08b90513b0c4fc17dfc0251754c1b5de` | `b8c77549e00fc035485f9248551c6d71a2cd1ced` |  |
| `b0111b97f8a9805aa74e2c47b4ecde906901f70d` | `83d40401c1559b20bae8f3b26c3cfe735e9e25be` |  |
| `c4f7a9e289ffe194415735116dca7680dfacb81f` | `6d1e4ca553b77b639ee3964a79ec16131d178c1b` |  |
| `757329f1334e71741434ea259e8d8ad0d47aef47` | `06b9f2371491e3212a3fb8dabd0c23b168408fba` |  |
| `c3e813ca75493278c583bd7d41b112e6093ee1f6` | `00f7fdf1e010785adf685bd02c483398f3776b8a` |  |
| `000355102e71a1cd3e5b71cc2e62e50e98072209` | `7914af6214621fb16bfbc56b3989ecc16127d378` |  |
| `e4a3d98062810e92f2014cb30b240da030f1019c` | `77dde1cef1115af6ecc9582bacab43ebf53269f8` |  |
| `3b41547d0df04cfa352ebc5aca796f48a9c52a66` | `a37bc4b61f83e5597339afe60cd6b5e3beccb7d0` |  |
| `50543c30e201d7420426b64fe476aed15f97df50` | `fc7fb741f7e96e2b5d81f3073eb22617a4aa7467` |  |
| `2a4bc06683fb92a778dd5086bf85288df3e2b822` | `14ba6b383c6356b94eec78e67842c45e796d37a2` |  |
| `2a8d3188b399e11a261bbfb9ce9b73792e38b954` | `bb415cecf7965ebcffc4e22b232e4e46f25cded3` | dondurma-2 |
| `c0c44fcf26b74485d0516a1ea9c555f6d4ddaa36` | `2e10d8c7b6a9596041790a4e027e8f215e445807` |  |
| `497d71e272a250f213043ec4ed63c0f60924106f` | `5ce7b06e75b86ff95ee4ea5e05c996a19f4ef533` |  |
| `0bc505a343c7c2a1c40fa56f8ae409309af44903` | `0a7f108a75aed1997ef1045dfeb043567693f38a` |  |
| `a2717df9d3ffe9b570e07f1badd2ad6b2efa9e2c` | `a8e78c1666fb48cddb2e43ecf371ec4e7917ff88` |  |
| `7b9a11d23dc88a9db6f8ae9fb251eba6363548a4` | `f96123ec860d92488bcaece03bd6136c386d91d3` |  |
| `a72a1aa7858e0dab71b5a09ad250c3396581b134` | `8de628b5cfd68f1dd16754810562166a8686b15b` |  |
| `95d8f0b0b8b8a2f5fe2c6a6c4508d9eb9b05a888` | `2650cb72bbc71530cde5755f2dc9386ff46f765d` |  |
| `87c19ad5dc138c6263164ae3e19d25906057708b` | `78fe7c8eccc2f81bf5f7fd88bd4f3764ea999bb5` |  |
| `6b7591d6ae7c7dc8d8ff3d7c4ca991469431203e` | `5a537787610d20645765347ab602b9b6dde56579` |  |
| `7fe4cca8d2dc0e4ecc9ca6378b40a2000c1afb13` | `3fb9504ba0efb25bf1eb71c7107237e31fcc39e9` |  |
| `a8e532ca6c08d4aae29ea23c0f3fd26f31ed4a38` | `392d60a0342dec1f814336ee8541bbcdc9390ef3` |  |
| `d30d619901d37f40f049779eb7e51def1599542d` | `1b7006ca674331c7d685e3144407503f317693c5` |  |
| `213ab5e84114ec3edc641f9d02d32cc7efbd8158` | `3338874ad6b819d0442a526e3547aa0aecc2b342` |  |
| `d3f3246604f67fa7b514b029cfaec97fe2d79aa7` | `6c6ec0a3b52fad6af5b6a1eb62407df6fc6c9204` |  |
| `6b32f3bd193fd3368182e13b615c8854773416e5` | `83c0d1c526e0565bec1d90f1edb241395d8463d1` |  |
| `da1718be700f8850ebca7c8ee89fa1dba6e65e6e` | `ca80ab823d03f9ac1e6792289d0a720c8e33e03b` |  |
| `1161ee7fa4aa2fed142b51e89a7932e31cb059f1` | `354920102fc1ebc7290d18b7689690bc9679f820` |  |
| `3d0f0b3faa0d2cf819a811d0bd635ef5fa528c80` | `a9af878cee3770255520710d491f84212b253ffd` |  |
| `fd63163f4cd02c076e361cf962ac61a96e416f9b` | `2f2e480b1d768bb960800e9936b25ced400523b2` |  |
| `5f09fea45b60ebeac52e1e8597efcb868a427da3` | `a07243b6170571a867ff253ff946340d2665596f` |  |
| `9fd1956cafedbb37beedf9680ec22f2cfd77b7fe` | `b0a10f6e8659cac0f9ac9b59072d713d4cd9c9d9` |  |
| `6eef4ee0f4581c6961cd67e32214a7d041971c2d` | `31fc05df32bfa2df82302c82bf9e2d6c40407609` |  |
| `bc8c31e25cc9bb9a0f4416ce006b00eb4d0cf3ba` | `26375f0e72cce6ad0e527a43f25fe7f9872d31a6` |  |
| `25390adc61dc3180ba28a3d44332c5739422873f` | `16f5a4dade6cd27f56cec8d6466366ddfeb91864` |  |

## Later commits

One commit here can hold several of the original. The notes and `start.json` of the counted runs of `alk_env/` name the originals: `3fadcb7` fixed its rules, `9904c05` its version 1 and `ec5256d` its version 2, each before the run it was meant for. Those steps are not separate commits here, so this page can only state their order and dates; `alk_env/frozen.sha256` holds the hashes of version 2. Some audit scripts in `runs/audit_alk/` ask git for the originals, so they do not run here; their outputs are kept.

| Original | Date | Contained in |
|---|---|---|
| `8350c2ae950bf37a579194eb60213405d789cfc9` | 27 December 2026, 19:37 | `66d9101c07e5f5d37335f5838c33cfa593f6c9af` |
| `a75a8aea90f13ff0d30cc2cc56ffc33c13ea57b8` | 27 December 2026, 19:43 | `66d9101c07e5f5d37335f5838c33cfa593f6c9af` |
| `274ce706426a9a81e924d55e7b57aa9e029f3c1b` | 27 December 2026, 20:10 | `66d9101c07e5f5d37335f5838c33cfa593f6c9af` |
| `14436f6abbb66e7ae8c1ab3dee8879479224941c` | 28 December 2026, 09:20 | `66d9101c07e5f5d37335f5838c33cfa593f6c9af` |
| `1778d4105541367a6e381f8a55a733fa3da5a219` | 28 December 2026, 09:42 | `66d9101c07e5f5d37335f5838c33cfa593f6c9af` |
| `cb9242cbe06eb89352e2cbf04c544a96d00dbcb3` | 28 December 2026, 09:57 | `5eeafca308cf231744b2900ec67bc52ecc6e2959` |
| `b274a3355ce9d5b5f160d6d1afbcb65f6b86b759` | 28 December 2026, 09:58 | `5eeafca308cf231744b2900ec67bc52ecc6e2959` |
| `012cbd44d00d4c9e21538b95dc755278c261ede4` | 28 December 2026, 09:58 | `5eeafca308cf231744b2900ec67bc52ecc6e2959` |
| `e40f8aee33f4ec1a3dc1b4e7c61915a3c8249fba` | 28 December 2026, 10:27 | `5eeafca308cf231744b2900ec67bc52ecc6e2959` |
| `a936a54c9ed42d4adb1f297f7b558c0c60ec0f5e` | 28 December 2026, 10:49 | `5eeafca308cf231744b2900ec67bc52ecc6e2959` |
| `5d207f98ad8a7820e9f5838f948d8e40eded4f35` | 28 December 2026, 10:50 | `5eeafca308cf231744b2900ec67bc52ecc6e2959` |
| `d7456d77865e4c4af6145e2d901ba77110b3527c` | 28 December 2026, 10:51 | `5eeafca308cf231744b2900ec67bc52ecc6e2959` |
| `155f92814e9f17e11cb897ef900a80de27705576` | 28 December 2026, 13:26 | `762c8d40351d54bd45b73b1eefc79c4a2b101a2e` |
| `0c463fedcc1acae09e99d0d6453f063b1668de92` | 28 December 2026, 13:38 | `762c8d40351d54bd45b73b1eefc79c4a2b101a2e` |
| `05eed732ef08816a2ed88747a81a5b924065ab84` | 28 December 2026, 13:50 | `762c8d40351d54bd45b73b1eefc79c4a2b101a2e` |
| `9418cce9debbcba019b17ee11707e1db60b52f1f` | 28 December 2026, 13:50 | `762c8d40351d54bd45b73b1eefc79c4a2b101a2e` |
| `9a478caec32e361d50fe690c4da71120ef943654` | 28 December 2026, 14:08 | `762c8d40351d54bd45b73b1eefc79c4a2b101a2e` |
| `d6296f095318f95a1ff12c0f1b11155996ff1310` | 28 December 2026, 14:11 | `762c8d40351d54bd45b73b1eefc79c4a2b101a2e` |
| `da18a4c18908885c2ff0bf86fa73075863255f64` | 28 December 2026, 14:11 | `762c8d40351d54bd45b73b1eefc79c4a2b101a2e` |
| `100b060a4d62bb9834a2557601738ab9856ab6f7` | 28 December 2026, 14:24 | `762c8d40351d54bd45b73b1eefc79c4a2b101a2e` |
| `4b393da596a00ceee173569f1c8e037db4bffad1` | 28 December 2026, 14:25 | `2d32f36771dd0e0ccc105ff779d86eee50ef9143` |
| `be462a209c496d56667d592301cdaa5b42636c24` | 28 December 2026, 14:32 | `2d32f36771dd0e0ccc105ff779d86eee50ef9143` |
| `75a7595b0f1d34ee26f861267710f520f1e1eb0a` | 28 December 2026, 14:49 | `2d32f36771dd0e0ccc105ff779d86eee50ef9143` |
| `441524d329a02dadec32f9c1dfcebca3543ef09d` | 28 December 2026, 15:09 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `427b8aba8b501f12de1282cc1ff8b6fa82dbe592` | 28 December 2026, 15:15 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `07a6363dc931c0e461306e1cff4768cf285c5917` | 28 December 2026, 15:26 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `50127f53554ead93620e392a5b9c9fa446c73704` | 29 December 2026, 19:29 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `6789d59592114f0839dc468a60d29b69fce1c782` | 29 December 2026, 19:30 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `01ce28df03cfd3431ff24ff42a01e4220d5dd038` | 29 December 2026, 19:34 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `6dce9c9033bba69ef01057c0ef516426a72ff284` | 29 December 2026, 19:42 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `7ddb6aacdab8130e3fe79d05a2e944a4df58106d` | 29 December 2026, 20:01 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `b41c2468c64ad4a9177573808ea63ffea4da72d2` | 29 December 2026, 20:30 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `3fadcb76a044dcd5d3bd503e35a3b6133155ecd1` | 29 December 2026, 21:39 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `9904c054ca301c393882d7e0e14731ea11adfd8d` | 30 December 2026, 01:23 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `aa5014234981068be086970d6350f7c5d25546c9` | 30 December 2026, 01:42 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `bb7ec6d83cf6f4b069f7e5329b9986f222f1428e` | 30 December 2026, 09:17 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `37276396043a7e0fdff244972934550d9573d933` | 30 December 2026, 09:27 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `2cc2133c550c268eca2dcafd53577de860fc37cb` | 30 December 2026, 12:10 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `9d16df9a2be6ec35dc3d5fa0f36f732c0aaf5ba1` | 30 December 2026, 13:04 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `ec5256d19bbdb7728617456ed73eb4d9e613935a` | 30 December 2026, 13:21 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `1b9ac416caee610bd6a9ccc09a77a82584735649` | 30 December 2026, 13:41 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `1df329d2afa2e5542055d92977881ee445aa86fe` | 30 December 2026, 16:58 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `910f9a7745386f149bc26dcbe3264883c8c5525e` | 30 December 2026, 17:09 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `aa471cace3aa2c5351444b1fc038907871e7a7fe` | 30 December 2026, 18:03 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `ba2a7cb5c676b6c5ac726d2faf2d585c3ae60a49` | 30 December 2026, 18:15 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `747af06a5e606042cfaf847b9402f6fcff3b7b0e` | 30 December 2026, 19:09 | `a92431cb11cd13484289ce1b324ecf17095dbabc` |
| `0df6680eb21e2a30978988e5bd63d5615cfb00e1` | 30 December 2026, 21:19 | `a56d8db597f7c67ff3ed742915172a686bad5303` |
| `4368d5ce8a39c4dc77e98ede30170b434e59dea0` | 31 December 2026, 02:39 | `a56d8db597f7c67ff3ed742915172a686bad5303` |
| `7900343fabc2a41e250cab7c0589cde04b631d04` | 31 December 2026, 02:40 | `a56d8db597f7c67ff3ed742915172a686bad5303` |
| `f899fe1a5f4de17719c18426b8d091e0e99eff95` | 31 December 2026, 14:05 | `a56d8db597f7c67ff3ed742915172a686bad5303` |
| `9dc74b8278e1272540fc590e2dd8d3991b06291a` | 31 December 2026, 14:17 | `878f232e6d1b8d8b1c892eff97938244e3cdbc8a` |
| `e87c9224ad6788b5e2950de147a7f89173474ffb` | 31 December 2026, 14:21 | `878f232e6d1b8d8b1c892eff97938244e3cdbc8a` |
| `1ae7e4f70d8b090a7f90c73d949a62c5fd03c9fe` | 31 December 2026, 14:55 | `66b449c3565b8b8f677b64a0606d8cc90da8c6f9` |
