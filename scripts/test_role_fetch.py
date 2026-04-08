import asyncio
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../backend_fastapi')))

from backend_fastapi.db.database import get_db
from backend_fastapi.services.workflow_role_service import WorkflowRoleService

async def main():
    async for db in get_db():
        svc = WorkflowRoleService()
        # let's try reading entity_id = 91 which has dynamic roles based on user screenshot
        # Or just generic list [91]
        res = await svc.get_batch_entity_role_assignments(db, "requirement", [217, 91])
        print("RESULT:")
        print(res)
        break

if __name__ == "__main__":
    asyncio.run(main())
