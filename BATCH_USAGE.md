# 批量文章发布工具使用说明

## 文件说明

| 文件 | 用途 |
|------|------|
| `titles.txt` | 73篇文章标题，一行一个 |
| `batch_publish.py` | 批量执行脚本 |
| `batch_progress.json` | 进度记录（自动生成），支持断点续传 |

## 基本用法

```bash
# 从第1篇开始，逐个生成+推送到草稿箱（自动跳过已完成的）
/home/linuxbrew/.linuxbrew/bin/python3 batch_publish.py

# 先看看哪些会被处理，不实际执行
/home/linuxbrew/.linuxbrew/bin/python3 batch_publish.py --dry-run

# 从第N篇开始（比如之前跑到第10篇断了，从第11篇继续）
/home/linuxbrew/.linuxbrew/bin/python3 batch_publish.py --start 11

# 只重试之前失败的标题
/home/linuxbrew/.linuxbrew/bin/python3 batch_publish.py --retry-failed
```

## 断点续传

脚本每处理完一篇就会写入 `batch_progress.json`，中途中断（Ctrl+C）后再次运行会自动跳过已完成的，从断点继续。

## 进度文件格式

`batch_progress.json` 示例：
```json
{
  "done": [0, 1, 2],
  "failed": {"5": "某个失败的标题"},
  "total": 73
}
```

- `done` — 已完成标题的索引列表（0-based）
- `failed` — 失败的标题，key 是索引，value 是标题文本
- 处理完想要重置进度，直接删掉这个文件即可

## 参数一览

| 参数 | 作用 |
|------|------|
| `--dry-run` | 只列出待处理标题，不实际执行 |
| `--start N` | 从第 N 个标题开始（N 从 1 开始） |
| `--retry-failed` | 只重试 progress 里标记为 failed 的标题 |

## 注意事项

- 每篇约需 3-5 分钟（文章生成 + 3张配图 + 封面 + 推送）
- 73篇全部跑完预估 4-6 小时
- 如果 AC_AI 图服务余额不足，文章仍会生成，只是配图会跳过
- Gemini API 如果有配额限制（免费版每分钟/每天有上限），脚本会自动回退到备用模型
