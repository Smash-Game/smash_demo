# Smash 開発用配布基盤

## 目的
開発関係者向けに Windows x64 版を配布する。一般公開・本番運用は対象外。
本書は設計案の統合版。実装・実機検証・リポジトリへの反映は未実施。

## 読む順序
1. [要件](01-requirements.md)
2. [アーキテクチャ](02-architecture.md)
3. [パッケージ化](03-packaging.md)
4. [Launcher](04-launcher.md)
5. [Manifest](05-manifest.md)
6. [CI/CD](06-ci-cd.md)
7. [データ管理](07-data-management.md)
8. [Phase 0 調査・引き継ぎ](08-phase0-review.md)

既存の `../development-distribution.md` は維持する。内容の照合と入口としての整理はリポジトリ反映時に行う。

## 状態
- 確定方針：開発用限定配布、Windows x64、PyInstaller onedir、ZIP、WPF Launcher、GitHub Actions、R2、ゲームとデータの分離。
- 調査結果：既存コードのパス・子プロセスは 08 を参照。配布対象は package ブランチを基本とし、配布時は対象コミットを指定する。
- 別途レビュー：配布のセキュリティ。レビュー完了までは配布開始を承認しない。
