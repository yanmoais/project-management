"""检查 pm_defect.description 列类型"""
import asyncio
from backend_fastapi.db.session import async_engine
from sqlalchemy import text

async def check():
    async with async_engine.connect() as conn:
        result = await conn.execute(text("SHOW COLUMNS FROM pm_defect WHERE Field='description'"))
        row = result.fetchone()
        print(f"列类型: {row}")

asyncio.run(check())
