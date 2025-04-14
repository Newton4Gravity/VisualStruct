from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.routes import router as upload_router
import uvicorn

app = FastAPI()
app.include_router(upload_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# This is added to support Gunicorn
if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=5000)