# NewsSemanticSearch

Web tim kiem tin tuc ngu nghia bang FastAPI, ChromaDB va Sentence Transformers.

## Luu y quan trong

Project nay la app Python co backend FastAPI va API `/api/search`, nen khong the public bang GitHub Pages mot minh. GitHub Pages chi phu hop voi web tinh HTML/CSS/JS. Cach dung dung la:

1. Dua source code len GitHub.
2. Ket noi repo GitHub voi mot nen tang chay backend nhu Render.
3. Render se tao link public dang `https://ten-app.onrender.com`.

## Chay local

```powershell
cd C:\Users\BINH\Downloads\ProjectPython
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app:app --reload
```

Mo trinh duyet tai:

```text
http://127.0.0.1:8000
```

Lan chay dau tien co the mat vai phut vi app can tai model embedding va tao lai `chroma_db/` tu `cleaned_news.csv`.

## Dua len GitHub

Repo hien tai cua ban dang tro toi:

```text
https://github.com/binh010579-rgb/ProjectPythonnhom7.git
```

Chay cac lenh nay trong thu muc project:

```powershell
cd C:\Users\BINH\Downloads\ProjectPython
git status
git add app.py embedding.py vector_db.py static templates cleaned_news.csv requirements.txt Procfile render.yaml README.md .gitignore
git commit -m "Prepare FastAPI app for deployment"
git push -u origin main
```

Khong dua cac thu muc/file nay len GitHub:

```text
venv/
__pycache__/
chroma_db/
database.py
readfilecsv.py
data_cleaning_pipeline.py
crawler_fixed.py
raw_news.csv
```

Ly do: `venv/` rat nang, `chroma_db/` co the tao lai, `raw_news.csv` la du lieu tho, va cac file MySQL local co thong tin nhay cam.

## Deploy bang Render

1. Vao Render va tao `New Web Service`.
2. Ket noi voi repo GitHub `ProjectPythonnhom7`.
3. Chon runtime Python.
4. Dat Build Command:

```text
pip install -r requirements.txt
```

5. Dat Start Command:

```text
uvicorn app:app --host 0.0.0.0 --port $PORT
```

6. Bam deploy. Khi build xong, Render se cap link public cho web.

## Tai lieu tham khao

- GitHub Pages la static hosting: https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages
- Render huong dan deploy FastAPI: https://render.com/docs/deploy-fastapi
