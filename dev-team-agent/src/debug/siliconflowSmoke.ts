/**
 * SiliconFlow 烟雾调试脚本。
 *
 * 使用环境变量中的密钥拉取模型目录并尝试调用一个聊天模型。
 */
async function main(): Promise<void> {
  const apiKey = process.env.SILICONFLOW_API_KEY;
  if (!apiKey) {
    throw new Error('未设置 SILICONFLOW_API_KEY 环境变量。');
  }

  const baseUrl = process.env.SILICONFLOW_BASE_URL ?? 'https://api.siliconflow.com/v1';
  const models = await fetchModels(baseUrl, apiKey);
  console.log(`已获取 ${models.length} 个模型。`);

  const selectedModel =
    process.env.SILICONFLOW_MODEL ?? pickPreferredModel(models);
  if (!selectedModel) {
    throw new Error('未找到可用聊天模型。');
  }

  console.log(`使用模型：${selectedModel}`);
  const content = await callChat(baseUrl, apiKey, selectedModel);
  console.log('模型响应：');
  console.log(content);
}

/**
 * 拉取模型目录。
 *
 * Args:
 * baseUrl: API 基础地址。
 * apiKey: SiliconFlow 密钥。
 *
 * Returns:
 * 返回模型 ID 列表。
 */
async function fetchModels(baseUrl: string, apiKey: string): Promise<string[]> {
  const response = await fetch(`${baseUrl.replace(/\/$/, '')}/models`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${apiKey}`,
    },
  });

  if (!response.ok) {
    const message = await response.text();
    throw new Error(`模型目录请求失败 [${response.status}] ${message}`);
  }

  const payload = (await response.json()) as {
    data?: Array<{ id?: string }>;
  };

  return (payload.data ?? [])
    .map((item) => item.id ?? '')
    .filter((item) => item.length > 0);
}

/**
 * 选择优先模型。
 *
 * Args:
 * models: 模型列表。
 *
 * Returns:
 * 返回优先选择的模型标识。
 */
function pickPreferredModel(models: string[]): string | undefined {
  const preferred = [
    'Qwen/Qwen2.5-7B-Instruct',
    'Qwen/Qwen2.5-14B-Instruct',
    'Qwen/Qwen2.5-32B-Instruct',
    'THUDM/glm-4-9b-chat',
    'deepseek-ai/DeepSeek-V2.5',
    'Pro/Qwen/Qwen2.5-7B-Instruct',
  ];

  for (const candidate of preferred) {
    if (models.includes(candidate)) {
      return candidate;
    }
  }

  return models.find((item) => {
    const lowered = item.toLowerCase();
    return ![
      'embedding',
      'rerank',
      'image',
      'tts',
      'speech',
      'whisper',
    ].some((keyword) => lowered.includes(keyword));
  });
}

/**
 * 发起聊天请求。
 *
 * Args:
 * baseUrl: API 基础地址。
 * apiKey: SiliconFlow 密钥。
 * model: 模型标识。
 *
 * Returns:
 * 返回模型文本响应。
 */
async function callChat(
  baseUrl: string,
  apiKey: string,
  model: string,
): Promise<string> {
  const response = await fetch(`${baseUrl.replace(/\/$/, '')}/chat/completions`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${apiKey}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      model,
      temperature: 0.2,
      max_tokens: 256,
      stream: false,
      messages: [
        {
          role: 'system',
          content: '你是调试验证助手，请简短返回。',
        },
        {
          role: 'user',
          content: '请用一句中文说明你已连通，并返回当前使用的模型名。',
        },
      ],
    }),
  });

  if (!response.ok) {
    const message = await response.text();
    throw new Error(`聊天请求失败 [${response.status}] ${message}`);
  }

  const payload = (await response.json()) as {
    choices?: Array<{ message?: { content?: string } }>;
  };

  return payload.choices?.[0]?.message?.content?.trim() ?? '模型未返回文本。';
}

void main().catch((error) => {
  console.error(error instanceof Error ? error.message : String(error));
  process.exit(1);
});