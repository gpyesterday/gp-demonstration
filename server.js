import express from 'express';
import { execFile } from 'node:child_process';
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const PYTHON_BIN = 'python3';
const SCRIPT_PATH = path.join(__dirname, 'book_manager.py');
const DATA_FILE = path.join(__dirname, 'books.json');
const VALID_STATUSES = new Set(['읽고 있다', '읽었다', '읽지 않았다']);
const MAX_TITLE_LENGTH = 200;

const app = express();
const PORT = Number(process.env.PORT) || 3000;
const HOST = '0.0.0.0';

app.use(express.json({ limit: '64kb' }));
app.use(express.static(path.join(__dirname, 'public')));

function runPython(args) {
  return new Promise((resolve, reject) => {
    execFile(
      PYTHON_BIN,
      [SCRIPT_PATH, '--json', ...args],
      {
        cwd: __dirname,
        encoding: 'utf-8',
        timeout: 5000,
        maxBuffer: 1024 * 1024,
        env: { ...process.env, PYTHONIOENCODING: 'utf-8' },
      },
      (err, stdout, stderr) => {
        const output = (stdout || '').trim();
        let parsed = null;
        if (output) {
          try {
            parsed = JSON.parse(output);
          } catch {
            parsed = null;
          }
        }

        if (parsed && parsed.ok === true) {
          resolve(parsed);
          return;
        }

        if (parsed && parsed.ok === false) {
          const statusCode =
            parsed.code === 'NOT_FOUND' ? 404 : parsed.code === 'VALIDATION_ERROR' ? 400 : 500;
          const apiErr = new Error(parsed.error || '처리 중 오류가 발생했습니다.');
          apiErr.statusCode = statusCode;
          reject(apiErr);
          return;
        }

        const detail = (stderr || err?.message || 'Python 실행 오류가 발생했습니다.').trim();
        const apiErr = new Error(detail);
        apiErr.statusCode = 500;
        reject(apiErr);
      }
    );
  });
}

function parseBookId(rawId) {
  if (!/^\d+$/.test(String(rawId))) {
    return null;
  }
  const num = Number(rawId);
  return Number.isSafeInteger(num) && num > 0 ? num : null;
}

app.get('/api/books', async (req, res) => {
  try {
    const statusParam = typeof req.query.status === 'string' ? req.query.status.trim() : '';
    const args = ['list'];
    if (statusParam && statusParam !== '전체') {
      if (!VALID_STATUSES.has(statusParam)) {
        res.status(400).json({ error: '유효하지 않은 상태 필터입니다.' });
        return;
      }
      args.push(`--status=${statusParam}`);
    }
    const result = await runPython(args);
    res.json({
      books: result.books,
      counts: result.counts,
      statuses: result.statuses,
      file: result.file,
    });
  } catch (err) {
    res.status(err.statusCode || 500).json({ error: err.message });
  }
});

app.get('/api/books/raw', async (_req, res) => {
  try {
    const content = await fs.readFile(DATA_FILE, 'utf-8');
    res.json({ file: 'books.json', content });
  } catch (err) {
    if (err && err.code === 'ENOENT') {
      res.json({ file: 'books.json', content: '[]\n' });
      return;
    }
    res.status(500).json({ error: 'books.json 파일을 읽을 수 없습니다.' });
  }
});

app.post('/api/books', async (req, res) => {
  const title = typeof req.body?.title === 'string' ? req.body.title.trim() : '';
  const status =
    typeof req.body?.status === 'string' && req.body.status.trim()
      ? req.body.status.trim()
      : '읽지 않았다';

  if (!title) {
    res.status(400).json({ error: '도서명을 입력해 주세요.' });
    return;
  }
  if (title.length > MAX_TITLE_LENGTH) {
    res.status(400).json({ error: `도서명은 ${MAX_TITLE_LENGTH}자 이하로 입력해 주세요.` });
    return;
  }
  if (!VALID_STATUSES.has(status)) {
    res.status(400).json({ error: '상태는 읽고 있다, 읽었다, 읽지 않았다 중 하나여야 합니다.' });
    return;
  }

  try {
    const result = await runPython(['add', `--title=${title}`, `--status=${status}`]);
    res.status(201).json({ book: result.book, counts: result.counts });
  } catch (err) {
    res.status(err.statusCode || 500).json({ error: err.message });
  }
});

app.patch('/api/books/:id', async (req, res) => {
  const bookId = parseBookId(req.params.id);
  if (bookId === null) {
    res.status(400).json({ error: '올바른 도서 ID가 아닙니다.' });
    return;
  }

  const status = typeof req.body?.status === 'string' ? req.body.status.trim() : '';
  if (!VALID_STATUSES.has(status)) {
    res.status(400).json({ error: '상태는 읽고 있다, 읽었다, 읽지 않았다 중 하나여야 합니다.' });
    return;
  }

  try {
    const result = await runPython(['update', `--id=${bookId}`, `--status=${status}`]);
    res.json({ book: result.book, counts: result.counts });
  } catch (err) {
    res.status(err.statusCode || 500).json({ error: err.message });
  }
});

app.delete('/api/books/:id', async (req, res) => {
  const bookId = parseBookId(req.params.id);
  if (bookId === null) {
    res.status(400).json({ error: '올바른 도서 ID가 아닙니다.' });
    return;
  }

  try {
    const result = await runPython(['delete', `--id=${bookId}`]);
    res.json({ deletedId: result.deleted_id, counts: result.counts });
  } catch (err) {
    res.status(err.statusCode || 500).json({ error: err.message });
  }
});

app.get('*', (_req, res) => {
  res.sendFile(path.join(__dirname, 'public', 'index.html'));
});

app.listen(PORT, HOST, () => {
  console.log(`도서 관리 서버 실행 중: http://${HOST}:${PORT}`);
});
