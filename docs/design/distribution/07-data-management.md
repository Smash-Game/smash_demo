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
| リプレイサムネイル | Data/replays/thumbnails/（暫定） |
| SQLite バックアップ | Data/backups/mastery.sqlite3.bak（配置案。現行実装は DB と同じ階層） |
| プロフィール／リプレイ交換ファイル | Data/exchange/ |
| 診断ログ | Logs/Diagnostics/frame_spikes.csv（暫定） |
| Launcher / Game ログ | Logs/ |

CPU 計測・ランキングの計測データ（現行ソースでは `.local/rankings/`）は今回のパッケージ対象外とし、配布版の `Data/` へ移行・保存しない。既存ソース実行環境のデータには変更を加えない。

上記は既存コードの保存単位に基づく配置案。`mastery.sqlite3` に複数種類の進行・履歴情報が同居するため、DBを分割せず単一ファイルとして扱う。サムネイルをリプレイ配下に置く案、交換ファイルを Data 配下に保持する案、診断 CSV を Logs 配下に置く案は設計上の暫定決定であり、容量・保持・削除ポリシーを Phase 1 で確認する。

## 原則
ゲーム更新・旧ビルド削除でユーザーデータを削除しない。ゲーム側がデータ形式を管理し、Launcher は内部形式を直接編集しない。標準アンインストールではデータを保持し、完全削除は別の明示操作とする。

データ形式の変更時は互換性と移行方法を個別に検討する。旧ビルド保持はデータの巻き戻しを保証しない。形式バージョンの独立管理を推奨する。

## ログ
Launcher とゲームを区別し、起動・終了、配布情報取得、インストール、更新失敗、ゲーム起動・終了、例外概要を記録する。保存期間・ローテーションは未確定。現行ゲームコードで永続的に出力する診断 CSV は `Spikes.save()` によるフレーム時間診断のみ確認できた。通常の Python logging は logger を定義・使用するが、ファイル handler の設定は確認できず、標準出力／標準エラー等の取り扱いは起動側のログ設計で定義する。

## 既存コードとの照合結果

- `MasteryStore` は DB の親ディレクトリを作成してから SQLite を開く。バックアップは DB と同じ親ディレクトリの `.bak` ファイルとして管理するため、配布版で `Data/backups/` へ置く場合はバックアップ処理側へ保存先の明示的な注入が必要。プロフィールのインポート時には同じ DB 親ディレクトリへ `.before-import-<UUID>` の退避ファイルを作成し、破損復旧時には `.corrupt-<UUID>` を残すため、これらも保持・容量・削除ポリシーの対象となる。
- `KeyConfig` は設定ファイルの親ディレクトリを作成して JSON を一時ファイル経由で保存する。
- リプレイは root を注入可能。サムネイルは `MasteryStore.path.parent / "thumbnails"` に保存されるため、現行の実装のまま DB を `Data/progress/` に移すとサムネイルも `progress/thumbnails` に配置される。`Data/replays/thumbnails/` を採用する場合は別途パス注入・分離が必要。
- プロフィール／リプレイ交換ファイルは `exchange_root` / `EXCHANGE` を参照し、インポート・エクスポート先を使用する。
- フレーム時間診断 CSV は `runner.py` が `.local/frame_spikes.csv` へ相対パスで保存しており、配布版では `Logs/Diagnostics/` への明示的なパス変更が必要。
- `theme.py` の画像・フォントは `assets/` を Working Directory 相対で参照する。リソース配置と実行ファイル基準の解決はパッケージ設計で別途対応する。

## 検証
キー設定・進行・リプレイが再起動と更新後も保持されること、開発版 .local に影響しないことを確認する。既存コードとの照合結果は 08 を参照。実機テストは未実施。

## 配布リソース（ユーザーデータとは別管理）

`theme.py` は Working Directory 相対の `assets/` から `p1.png`、`p2.png`、`ball.png`、`smash.png`、`card_heal.png`、`card_power.png`、`card_speed.png`、`card_smash.png` と `font.ttf` を参照する。現行 `package` ブランチの Git tree に `assets/` とこれらのファイルはなく、`.gitignore` にも `assets/` の除外指定はない。`.gitmodules` も存在しないため、submodule 管理は確認できない。配布に必要な実ファイルの所在・生成／取得手順は未確定であり、配布リソースの収集方法を決める前提条件とする。

## 一時ファイル・復旧ファイルの扱い

- SQLite バックアップは現行実装では DB と同じ階層に `<database>.bak` を作成する。`Data/backups/` へ分離する場合はバックアップ先を独立して指定できる設計が必要。
- DB のバックアップ更新時は `.tmp-<UUID>`、復旧時は `.restore-<UUID>` を一時作成し、置換後に削除する。復旧時の元 DB は `.corrupt-<UUID>` として保持される。
- プロフィールインポートでは `.before-import-<UUID>` を復元用スナップショットとして保持し、`.import-<UUID>` は処理終了時に削除する。`.before-import-*` と `.corrupt-*` は現行コードで自動削除されないため、保持上限・ユーザー確認付き削除・容量管理の仕様が必要。
- リプレイ保存は `<matchId>.tmp` から `<matchId>.smr` へ置換する。クリップインポートはリプレイ root 直下に `.import-<UUID>` を一時作成し、サムネイルは `<matchId>.tmp.png` から PNG へ置換する。これらは異常終了時に残る可能性があり、起動時の安全な回収方針を定義する。
- SQLite の一時ジャーナルファイル等は DB エンジンが管理する一時生成物として扱い、ゲーム側の通常データ移行対象にはしない。復旧時に `-journal`、`-wal`、`-shm` が存在する場合は現行コードが自動復元を拒否するため、手動復旧手順も必要。
