# 02 アーキテクチャ

GitHub → GitHub Actions（Test / Build / Package / Publish）→ Cloudflare R2 → Launcher → Game。

Launcher はインストール・更新・起動を担当する。ゲームはゲームプレイとユーザーデータを管理する。Python から Unity / C# への移行時も起動契約を維持することを目標とする。

## ローカル配置
基準：`%LOCALAPPDATA%\Smash\`

```text
Launcher/
Game/
  builds/<buildId>/
  staging/
  install-state.json
Data/
Logs/
```

- `builds/` はビルドごとの配置。現行と直前の最大2世代を保持する。
- `staging/` は更新中の一時領域。
- `install-state.json` は Launcher の管理情報。具体スキーマは 05 を参照。
- `Data/` は永続データ。`Logs/` はログ。

## 更新方針
新ビルドを別ディレクトリに配置してから使用ビルドを切り替える。失敗時は現行を維持する。ゲームデータ形式の巻き戻しは保証しない。
