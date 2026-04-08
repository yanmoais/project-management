import requests
APP_ID = 'cli_a8e4ff92d6b6900e'
APP_SECRET = 'mdurkV5XtJ34KPqcos0XTedXybqqvWeH'
res = requests.post('https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal', json={'app_id': APP_ID, 'app_secret': APP_SECRET})
token = res.json().get('tenant_access_token')
if token:
    headers = {'Authorization': f'Bearer {token}'}
    res_meta = requests.get('https://open.feishu.cn/open-apis/wiki/v2/spaces/get_node?token=Q4QDwyTP0iuSyFk0hVfcxzv6neh', headers=headers)
    print('Wiki Meta response:', res_meta.json())
