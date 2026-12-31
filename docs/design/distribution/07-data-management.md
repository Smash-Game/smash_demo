# 07 データ管理

## 保存先
配布版の基準は `%LOCALAPPDATA%\Smash\`。開発版は既存 `.local` を維持し、自動移行しない。

| データ | 配置方針 |
|---|---|
| ゲーム本体 | Game/builds/ |
| 更新作業 | Game/staging/ |
| インストール状態 | Game/install-state.json |
| キー設定 | Data/settings/key_bindings.json |
| 進行状況・プロフィール・試合履歴・クリップ・リプレイメタデータ・ローカル設定 | Data/progress/mastery.sqlite3 |
| リプレイ本体 | Data/replays/ |
| リプレイサムネイル | Data/replays/thumbnails/（採用方針。DBとは独立した保存先として注入） |
| SQLite バックアップ | Data/backups/mastery.sqlite3.bak（採用方針。バックアップ先を独立注入） |
| プロフィール／リプレイ交換ファイル | Data/exchange/ |
| 診断ログ | Logs/Diagnostics/frame_spikes.csv（暫定） |
| Launcher / Game ログ | Logs/ |

CPU 計測・ランキングの計測データ（現行ソースでは `.local/rankings/`）は今回のパッケージ対象外とし、配布版の `Data/` へ移行・保存しない。既存ソース実行環境のデータには変更を加えない。

上記を配布版の標準配置として採用する。`mastery.sqlite3` は複数種類の進行・履歴情報を保持するため単一ファイルとする。サムネイルはリプレイ資産として `Data/replays/thumbnails/` に分離し、DB親ディレクトリからの暗黙導出をやめて独立した `thumbnail_root` として注入する。バックアップも `Data/backups/` を独立した保存先として注入する。これらは既存実装の保存先をそのまま移すものではなく、Phase 1 で必要な設計変更として扱う。

## 原則
ゲーム更新・旧ビルド削除でユーザーデータを削除しない。ゲーム側がデータ形式を管理し、Launcher は内部形式を直接編集しない。標準アンインストールではデータを保持し、完全削除は別の明示操作とする。

データ形式の変更時は互換性と移行方法を個別に検討する。旧ビルド保持はデータの巻き戻しを保証しない。形式バージョンの独立管理を推奨する。

## ログ
Launcher とゲームを区別し、起動・終了、配布情報取得、インストール、更新失敗、ゲーム起動・終了、例外概要を記録する。保存期間・ローテーションは未確定。現行ゲームコードで永続的に出力する診断 CSV は `Spikes.save()` によるフレーム時間診断のみ確認できた。通常の Python logging は logger を定義・使用するが、ファイル handler の設定は確認できず、標準出力／標準エラー等の取り扱いは起動側のログ設計で定義する。

## 既存コードとの照合結果

- `MasteryStore` は DB の親ディレクトリを作成してから SQLite を開く。バックアップは DB と同じ親ディレクトリの `.bak` ファイルとして管理するため、配布版で `Data/backups/` へ置く場合はバックアップ処理側へ保存先の明示的な注入が必要。プロフィールのインポート時には同じ DB 親ディレクトリへ `.before-import-<UUID>` の退避ファイルを作成し、破損復旧時には `.corrupt-<UUID>` を残すため、これらも保持・容量・削除ポリシーの対象となる。
- `KeyConfig` は設定ファイルの親ディレクトリを作成して JSON を一時ファイル経由で保存する。
- リプレイは root を注入可能。現行サムネイル保存先は `MasteryStore.path.parent / "thumbnails"` だが、配布版では `Data/replays/thumbnails/` を標準とし、DB の配置に連動させず独立した `thumbnail_root` を注入する。ソース実行時の既定動作は互換性維持のため従来どおりとする。
- プロフィール／リプレイ交換ファイルは `exchange_root` / `EXCHANGE` を参照し、インポート・エクスポート先を使用する。
- フレーム時間診断 CSV は `runner.py` が `.local/frame_spikes.csv` へ相対パスで保存しており、配布版では `Logs/Diagnostics/` への明示的なパス変更が必要。
- `theme.py` の画像・フォントは `assets/` を Working Directory 相対で参照する。リソース配置と実行ファイル基準の解決はパッケージ設計で別途対応する。

## 検証
キー設定・進行・リプレイが再起動と更新後も保持されること、開発版 .local に影響しないことを確認する。既存コードとの照合結果は 08 を参照。実機テストは未実施。

## 配布リソース（ユーザーデータとは別管理）

`theme.py` は Working Directory 相対の `assets/` から `p1.png`、`p2.png`、`ball.png`、`smash.png`、`card_heal.png`、`card_power.png`、`card_speed.png`、`card_smash.png` と `font.ttf` を参照する。現行 `package` ブランチの Git tree に `assets/` とこれらのファイルはなく、`.gitignore` にも `assets/` の除外指定はない。`.gitmodules` も存在しないため、submodule 管理は確認できない。配布に必要な実ファイルの所在・生成／取得手順は未確定であり、配布リソースの収集方法を決める前提条件とする。

## 一時ファイル・復旧ファイルの扱い

- SQLite バックアップは現行実装では DB と同じ階層に `<database>.bak` を作成する。配布版では `Data/backups/mastery.sqlite3.bak` を標準とし、DB path と backup path を独立して指定できる設計にする。
- DB のバックアップ更新時は `.tmp-<UUID>`、復旧時は `.restore-<UUID>` を一時作成し、置換後に削除する。復旧時の元 DB は `.corrupt-<UUID>` として保持される。
- プロフィールインポートでは `.before-import-<UUID>` を復元用スナップショットとして保持し、`.import-<UUID>` は処理終了時に削除する。`.before-import-*` と `.corrupt-*` は現行コードで自動削除されないため、保持上限・ユーザー確認付き削除・容量管理の仕様が必要。
- リプレイ保存は `<matchId>.tmp` から `<matchId>.smr` へ置換する。クリップインポートはリプレイ root 直下に `.import-<UUID>` を一時作成し、サムネイルは `<matchId>.tmp.png` から PNG へ置換する。これらは異常終了時に残る可能性があり、起動時の安全な回収方針を定義する。
- SQLite の一時ジャーナルファイル等は DB エンジンが管理する一時生成物として扱い、ゲーム側の通常データ移行対象にはしない。復旧時に `-journal`、`-wal`、`-shm` が存在する場合は現行コードが自動復元を拒否するため、手動復旧手順も必要。

## 保持・クリーンアップ方針

- `.before-import-<UUID>` と `.corrupt-<UUID>` は復旧可能性を持つユーザーデータとして扱う。自動削除・件数上限による自動間引きは行わず、将来の管理 UI で内容・日時・サイズを提示したうえでユーザーが明示削除する。容量警告を出す場合も自動削除しない。
- `.tmp`、`.tmp.png`、`.import-<UUID>`、`.restore-<UUID>` 等は処理中の一時ファイルである。初期リリースでは起動時の一括削除を行わず、残存ファイルを診断対象としてログに記録する。将来クリーンアップを実装する場合は、ゲームプロセスが当該処理を実行中でないこと、ファイル形式・配置・経過時間を検証し、対象を限定する。
- SQLite の `-journal`、`-wal`、`-shm` は SQLite が管理するため、独自クリーンアップ対象に含めない。DB 接続・プロセス状態を確認せずに削除してはならない。
- ログ／診断 CSV のローテーション・保持期間は別途確定する。ユーザーデータとログのクリーンアップ規則を混同しない。
