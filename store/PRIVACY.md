# AI-PC Performance Monitor — Privacy Notice / プライバシー通知

Last updated: 2026-11-29

## English

AI-PC Performance Monitor is a local Windows desktop monitor. It does not create an account, connect to a developer-operated cloud service, or send telemetry to the publisher.

When you press **Start**, the app reads CPU, memory, disk, and supported local GPU readings. It also reads running process names, PIDs, memory use, and process start times to show the process list, display exact-name AI-related candidates, evaluate process alert rules, and verify a selected graceful close request. These process details are used locally for the active session and are excluded from saved metric history. A matching process name is only a candidate and is not proof of AI inference. The app does not read command lines, documents, file contents, prompts, model contents, or account credentials.

Monitoring remains off until you start it and stops when you press **Stop** or close the app. It does not run a persistent background monitor. Unsupported GPU or temperature readings remain unavailable rather than being fabricated as zero.

Alert rules are stored locally when you choose **Apply & save**. Metric history is kept in memory during the session and written to a local JSON file only when you explicitly choose **Save history**. The app provides an action to delete saved history. Optional Windows notifications are off by default and can be controlled in the app and Windows notification settings. The app itself sends no notification data to the publisher.

For support, use [GitHub Issues](https://github.com/shihuiarenjinba-png/AI-PC-Performance-Monitor/issues). Do not post private system information in a public issue.

## 日本語

AI-PC Performance MonitorはWindows上でローカル動作するモニターです。アカウントを作成せず、開発元が運営するクラウドサービスへ接続せず、計測データを開発元へ送信しません。

ユーザーが**計測開始**を押すと、CPU、メモリ、ディスク、および対応するローカルGPUの値を読み取ります。プロセス一覧表示、完全一致の名前によるAI関連候補の表示、プロセス条件のアラート、および選択したアプリへの通常終了要求の確認に、実行中プロセスの名前、PID、メモリ使用量、起動時刻も読み取ります。プロセス詳細は現在のセッション内でローカルに扱い、保存する計測履歴には含めません。プロセス名の一致は候補にすぎず、AI推論中の証拠ではありません。コマンドライン、文書、ファイル内容、プロンプト、モデル内容、アカウント認証情報は読み取りません。

監視はユーザーが開始するまで停止しており、**停止**を押すかアプリを閉じると終了します。常時バックグラウンドで監視しません。取得できないGPU・温度値はゼロに置き換えず「取得不可」として扱います。

アラートルールはユーザーが**設定を適用・保存**したとき端末内へ保存します。計測履歴はセッション中メモリに保持し、ユーザーが**履歴を保存**を明示的に選択した場合だけローカルJSONファイルへ出力します。保存履歴を削除する操作をアプリ内に用意しています。Windows通知は初期状態でオフです。アプリとWindowsの通知設定で制御でき、アプリから開発元へ通知内容を送信しません。

サポートは[GitHub Issues](https://github.com/shihuiarenjinba-png/AI-PC-Performance-Monitor/issues)から連絡できます。公開Issueに個人情報や非公開のシステム情報を投稿しないでください。
