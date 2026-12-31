# Smash 開発用配布基盤

## 目的
開発関係者向けに Windows x64 版を配布する。一般公開・本番運用は対象外。
本書群は配布基盤の詳細設計をまとめたもの。ゲーム本体・Launcher の実装、実機検証、配布は未実施。

## 読む順序
1. [要件](01-requirements.md)
2. [アーキテクチャ](02-architecture.md)
3. [パッケージ化](03-packaging.md)
4. [Launcher](04-launcher.md)
5. [Manifest](05-manifest.md)
6. [CI/CD](06-ci-cd.md)
7. [データ管理](07-data-management.md)
8. [Phase 0 調査・引き継ぎ](08-phase0-review.md)

概要設計は [開発版パッケージ配布設計](../development-distribution-design.md) を参照する。概要設計は全体方針、各ファイルは個別仕様を定義する。

## 状態
- 確定方針：開発用限定配布、Windows x64、PyInstaller onedir、ZIP、WPF / .NET 10 Launcher、GitHub Actions、Cloudflare R2、ゲーム本体とユーザーデータの分離。
- 調査結果：既存コードの保存パス・子プロセス・依存関係・パッケージ除外上の制約は [Phase 0 調査・引き継ぎ](08-phase0-review.md) を参照。
- 配布対象ブランチは `package` を基本とし、配布時に対象コミットを指定する。
- Phase 0 の基本設計と主要保存先の初期調査は完了扱い。依存関係の初期照合で msgpack 制約の不一致と、ランキング画面が静的 import されているため単純な PyInstaller excludes では除外できない点を確認し、解決方針を 03 / 08 に記録した。アセット所在・利用許諾、lock file、ランキング機能境界のソース変更、Windows 実機検証は未完了。実装、配布開始は未実施。
- 配布開始前に、配布対象者・アクセス範囲等の運用上の未確定事項を解消する。
