# Backend de PhisLens

Desde la raíz del repositorio:

```powershell
python -m uvicorn backend.main:app --reload --port 8000
```

La API queda documentada en `http://localhost:8000/docs`. El primer análisis puede tardar porque EasyOCR inicializa sus modelos de español e inglés; las siguientes solicitudes reutilizan el lector en memoria. Los archivos subidos se procesan en un temporal y se eliminan al terminar.

