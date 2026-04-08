from fastapi import APIRouter, UploadFile, File, HTTPException
import os
import uuid
import shutil
import pandas as pd
from pydantic import BaseModel
from backend_fastapi.core.config import settings
import requests
from bs4 import BeautifulSoup

router = APIRouter(tags=["文件管理"])

class ConvertRequest(BaseModel):
    file_url: str

@router.get("/get-feishu-title")
def get_feishu_title(url: str):
    """
    通过飞书开放平台 API 获取文档真实标题
    参数：
        url (str): 飞书文档链接
    返回：
        dict: 包含 code、msg、data 的响应字典，data 为文档标题字符串
    """
    # 从配置中心（Apollo）动态读取飞书凭证，严禁硬编码
    APP_ID = settings.FEISHU_APP_ID
    APP_SECRET = settings.FEISHU_APP_SECRET

    if not APP_ID or not APP_SECRET:
        return {"code": 500, "msg": "飞书应用凭证未配置，请联系管理员在配置中心设置 FEISHU_APP_ID 和 FEISHU_APP_SECRET", "data": None}

    try:
        # 1. 解析URL获取 token 和 type
        token = ""
        doc_type = ""
        if "/wiki/" in url:
            token = url.split("/wiki/")[1].split("?")[0].split("#")[0]
            doc_type = "wiki"
        elif "/docx/" in url:
            token = url.split("/docx/")[1].split("?")[0].split("#")[0]
            doc_type = "docx"
        elif "/sheets/" in url:
            token = url.split("/sheets/")[1].split("?")[0].split("#")[0]
            doc_type = "sheet"
        elif "/mindnotes/" in url:
            token = url.split("/mindnotes/")[1].split("?")[0].split("#")[0]
            doc_type = "mindnote"
        elif "/doc/" in url:
            token = url.split("/doc/")[1].split("?")[0].split("#")[0]
            doc_type = "doc"
            
        if not token:
            return {"code": 400, "msg": "不支持的飞书链接格式", "data": None}

        # 2. 获取 tenant_access_token
        res_auth = requests.post(
            "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
            json={"app_id": APP_ID, "app_secret": APP_SECRET},
            timeout=5
        ).json()
        
        access_token = res_auth.get("tenant_access_token")
        if not access_token:
            return {"code": 500, "msg": "获取飞书Token失败", "data": None}
            
        headers = {"Authorization": f"Bearer {access_token}"}
        title = ""

        # 3. 根据类型调用不同的API获取标题
        if doc_type == "wiki":
            res_node = requests.get(
                f"https://open.feishu.cn/open-apis/wiki/v2/spaces/get_node?token={token}",
                headers=headers,
                timeout=5
            ).json()
            if res_node.get("code") == 0:
                title = res_node["data"]["node"]["title"]
            else:
                feishu_msg = res_node.get("msg", "")
                feishu_code = res_node.get("code")
                # 跨主体权限不足属于可预期情况，静默降级，不向前端抛错误码
                if "permission" in feishu_msg.lower() or "tenant" in feishu_msg.lower() or feishu_code in (99991400, 99991401, 99991663):
                    return {"code": 200, "msg": "无访问权限（跨主体文档）", "data": None}
                return {"code": feishu_code, "msg": feishu_msg, "data": None}
        else:
            res_meta = requests.post(
                "https://open.feishu.cn/open-apis/drive/v1/metas/batch_query",
                headers=headers,
                json={
                    "request_docs": [
                        {"doc_token": token, "doc_type": doc_type}
                    ]
                },
                timeout=5
            ).json()
            
            if res_meta.get("code") == 0:
                metas = res_meta.get("data", {}).get("metas", [])
                if metas:
                    title = metas[0].get("title")
                else:
                    return {"code": 200, "msg": "文档不存在或无权限访问", "data": None}
            else:
                feishu_msg = res_meta.get("msg", "")
                feishu_code = res_meta.get("code")
                # 跨主体权限不足属于可预期情况，静默降级，不向前端抛错误码
                if "permission" in feishu_msg.lower() or "tenant" in feishu_msg.lower() or feishu_code in (99991400, 99991401, 99991663):
                    return {"code": 200, "msg": "无访问权限（跨主体文档）", "data": None}
                return {"code": feishu_code, "msg": feishu_msg, "data": None}

        if title:
            return {"code": 200, "msg": "success", "data": {"title": title, "url": url}}
        else:
            return {"code": 404, "msg": "无法获取标题", "data": None}
            
    except Exception as e:
        return {"code": 500, "msg": f"接口异常: {str(e)}", "data": None}

# Configuration
# This file is in backend_fastapi/routes/SystemManager/File_Router.py
# 1. SystemManager
# 2. routes
# 3. backend_fastapi
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UPLOAD_FOLDER = os.path.join(BACKEND_DIR, 'static', 'uploads')

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

@router.post('/upload')
async def upload_file(file: UploadFile = File(...)):
    if not file:
        return {'code': 400, 'msg': 'No file part', 'data': None}
    if not file.filename:
        return {'code': 400, 'msg': 'No selected file', 'data': None}
        
    try:
        # Generate unique filename
        ext = os.path.splitext(file.filename)[1]
        filename = f"{uuid.uuid4()}{ext}"
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        # Construct URL
        # Assuming static files are mounted at /static
        file_url = f"/static/uploads/{filename}"
        
        return {
            'code': 200, 
            'msg': 'success', 
            'data': {
                'name': file.filename,
                'url': file_url
            }
        }
    except Exception as e:
        return {'code': 500, 'msg': str(e), 'data': None}

@router.post('/convert_preview')
async def convert_file_for_preview(request: ConvertRequest):
    """
    Convert file for preview.
    Currently supports: .xls -> .xlsx
    """
    file_url = request.file_url
    if not file_url:
        return {'code': 400, 'msg': 'No file url provided', 'data': None}
        
    try:
        # Extract filename from URL (e.g. /static/uploads/uuid.xls)
        filename = os.path.basename(file_url)
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        
        if not os.path.exists(file_path):
            return {'code': 404, 'msg': 'File not found', 'data': None}
            
        name, ext = os.path.splitext(filename)
        ext = ext.lower()
        
        if ext == '.xls':
            try:
                # Convert .xls to .xlsx
                new_filename = f"{name}.xlsx"
                new_file_path = os.path.join(UPLOAD_FOLDER, new_filename)
                
                # Check if already converted
                if not os.path.exists(new_file_path):
                    try:
                        # Try reading as standard xls (OLE2)
                        xls = pd.read_excel(file_path, sheet_name=None, engine='xlrd')
                        
                        # Write xlsx
                        with pd.ExcelWriter(new_file_path, engine='openpyxl') as writer:
                            for sheet_name, df in xls.items():
                                df.to_excel(writer, sheet_name=sheet_name, index=False)
                    except Exception as e_xls:
                        print(f"Standard xls read failed: {e_xls}, trying HTML/XML...")
                        try:
                            # Try reading as HTML table (common for some systems exporting 'xls')
                            dfs = pd.read_html(file_path)
                            if dfs:
                                with pd.ExcelWriter(new_file_path, engine='openpyxl') as writer:
                                    for i, df in enumerate(dfs):
                                        sheet_name = f"Sheet{i+1}"
                                        df.to_excel(writer, sheet_name=sheet_name, index=False)
                            else:
                                raise Exception("No tables found in HTML file")
                        except Exception as e_html:
                            raise Exception(f"Failed to convert xls: {e_xls} | {e_html}")
                            
                return {
                    'code': 200,
                    'msg': 'success',
                    'data': {
                        'url': f"/static/uploads/{new_filename}",
                        'type': 'xlsx'
                    }
                }
            except Exception as e:
                print(f"Error converting .xls to .xlsx: {e}")
                # Fallback to original file if conversion fails
                return {
                    'code': 500,
                    'msg': f"Conversion failed: {str(e)}",
                    'data': None
                }
        
        # Default: return original
        return {
            'code': 200,
            'msg': 'success',
            'data': {
                'url': file_url,
                'type': ext.lstrip('.')
            }
        }
        
    except Exception as e:
        return {'code': 500, 'msg': str(e), 'data': None}
