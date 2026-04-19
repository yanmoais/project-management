import React, { useState } from 'react';
import { ChatSidebar } from './components/ChatSidebar';
import { Workspace } from './components/Workspace';
import { ChatMessage, TestModule, AppPhase, AnalysisContext } from './types';

// Mock data generator for simulation
const generateMockModules = (): TestModule[] => [
  {
    id: 'm1',
    title: '微信扫码支付核心流程',
    points: [
      { id: 'p1', title: '用户扫描有效二维码拉起支付面板', selected: true, cases: [] },
      { id: 'p2', title: '扫描已过期二维码的处理', selected: true, cases: [] },
      { id: 'p3', title: '支付金额大于账户余额的情况', selected: true, cases: [] },
      { id: 'p4', title: '弱网环境下的支付状态同步', selected: false, cases: [] },
    ]
  },
  {
    id: 'm2',
    title: '支付安全与通知',
    points: [
      { id: 'p5', title: '支付成功后系统的异步回调通知', selected: true, cases: [] },
      { id: 'p6', title: '重复点击支付按钮的幂等性拦截', selected: true, cases: [] },
    ]
  }
];

const generateMockCases = (modules: TestModule[]): TestModule[] => {
  return modules.map(m => ({
    ...m,
    points: m.points.map(p => {
      if (!p.selected) return p;
      return {
        ...p,
        cases: [
          {
            id: `${p.id}-c1`,
            title: `验证 [${p.title}] - 正常路径`,
            preconditions: '测试环境网络正常。用户拥有有效且足额的微信账号。',
            steps: '1. 打开测试终端，扫描指定二维码。\n2. 在弹出的支付确认面板点击提交。\n3. 输入正确的支付密码。',
            expected: '前端提示"支付成功"，且后台接收到微信支付成功的回调通知。',
            selected: true,
          },
          {
            id: `${p.id}-c2`,
            title: `验证 [${p.title}] - 异常边界`,
            preconditions: '测试环境网络延迟，或用户中途退出。',
            steps: '1. 扫描二维码。\n2. 点击提交并在密码输入环节强制退出应用。',
            expected: '该笔订单状态保持为"待支付"，且支持再次发起支付，未发生重复扣款。',
            selected: true,
          }
        ]
      };
    })
  }));
};

export default function App() {
  // Global States
  const [showHistory, setShowHistory] = useState(true);
  const [phase, setPhase] = useState<AppPhase>('idle');
  const [modules, setModules] = useState<TestModule[]>([]);
  const [context, setContext] = useState<AnalysisContext | null>(null);
  
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 'init',
      role: 'agent',
      content: '您好！我是您的智能QA助理。我已经收到了您的需求上下文。请问您想重点测试哪些场景？您可以直接回复我，或者让我为您自动提取所有测试点大纲。',
      timestamp: new Date()
    }
  ]);

  // Simulate AI streaming response
  const appendMessage = (role: 'user' | 'agent', content: string, action?: 'view_points' | 'view_cases') => {
    setMessages(prev => [...prev, {
      id: Date.now().toString(),
      role,
      content,
      timestamp: new Date(),
      action
    }]);
  };

  const handleStartNewSession = () => {
    setShowHistory(false);
    setPhase('idle');
    setContext(null);
    setModules([]);
    setMessages([]);
  };

  const handleContextComplete = (ctx: AnalysisContext) => {
    setContext(ctx);
    setShowHistory(false); // Ensure history is hidden once context is provided
    
    const contextMsg = [
      ctx.description ? `描述: "${ctx.description}"` : '',
      ctx.files.length > 0 ? `上传了 ${ctx.files.length} 份附件文档` : ''
    ].filter(Boolean).join('，并');

    setMessages([
      {
        id: 'init',
        role: 'agent',
        content: `已收到分析目标（${contextMsg}）。正在为您加载上下文并初始化分析引擎... 稍后将为您展示初步提取的测试点大纲。`,
        timestamp: new Date()
      }
    ]);
    
    setPhase('generating_points');
    setTimeout(() => {
      appendMessage('agent', '已完成初始提取！请在右侧知识工作台查看。您可以直接修改这些节点，或者取消勾选不需要的分支。确认后点击右上角的"生成测试用例"。', 'view_points');
      setModules(generateMockModules());
      setPhase('reviewing_points');
    }, 2000);
  };

  const handleClearContext = () => {
    setShowHistory(true);
    setPhase('idle');
    setContext(null);
    setModules([]);
    setMessages([]);
  };

  const handleSendMessage = (text: string) => {
    if (!text.trim()) return;
    
    // If we are in history view and user types, transition to chat view immediately
    if (showHistory) {
       setShowHistory(false);
       setMessages([{
         id: 'msg-1',
         role: 'user',
         content: text,
         timestamp: new Date()
       }]);
       
       // Pretend we are generating generic points based on their text
       setPhase('generating_points');
       setTimeout(() => {
         setMessages(prev => [...prev, {
           id: 'msg-2',
           role: 'agent',
           content: '基于您的描述，我已经快速梳理了相关的测试点结构，请在右侧查看并确认。',
           timestamp: new Date(),
           action: 'view_points'
         }]);
         setModules(generateMockModules());
         setPhase('reviewing_points');
       }, 1500);
       return;
    }

    appendMessage('user', text);

    // Simulated Regenerate Loop based on edits
    const hasEdits = modules.some(m => m.isEdited || m.points.some(p => p.isEdited || p.cases?.some(c => c.isEdited)));
    
    if (phase === 'reviewing_points' || phase === 'reviewing_cases') {
      const isPointsPhase = phase === 'reviewing_points';
      const action = isPointsPhase ? 'view_points' : 'view_cases';
      
      if (hasEdits) {
         setPhase(isPointsPhase ? 'generating_points' : 'generating_cases');
         appendMessage('agent', `已捕获您刚才在右侧做出的修改。正在基于您的调整重新编排内容...`);
         
         setTimeout(() => {
           appendMessage('agent', `右侧${isPointsPhase ? '大纲' : '文档'}已更新。我结合您的修改为您扩展了相关的测试场景。`, action);
           // Mocking generation - remove isEdited tags to simulate fresh state
           setModules(prev => prev.map(m => ({
             ...m,
             isEdited: false,
             points: m.points.map(p => ({
               ...p,
               isEdited: false,
               cases: p.cases?.map(c => ({...c, isEdited: false})) || []
             }))
           })));
           setPhase(isPointsPhase ? 'reviewing_points' : 'reviewing_cases');
         }, 2000);
      } else {
         appendMessage('agent', '收到，我已经记下了您的意见。您可以继续直接编辑文本，或随时生成标准化测试用例文档。');
      }
    } else if (phase === 'idle' && context) {
      appendMessage('agent', '收到指令。正在结合您上传的上下文重新梳理测试点...');
      setPhase('generating_points');
      setTimeout(() => {
        appendMessage('agent', '测试点结构已生成，请在右侧查阅。', 'view_points');
        setModules(generateMockModules());
        setPhase('reviewing_points');
      }, 1500);
    }
  };

  const handleGenerateCases = () => {
    setPhase('generating_cases');
    appendMessage('user', '请将右侧所有打勾的测试点分支，转换成标准测试用例文档。');
    setTimeout(() => {
      appendMessage('agent', '测试用例文档编排完成。格式为标准的：前置条件、执行步骤、预期结果。支持内联编辑。', 'view_cases');
      setModules(generateMockCases(modules));
      setPhase('reviewing_cases');
    }, 2500);
  };

  const updateModule = (moduleId: string, newModule: TestModule) => {
    setModules(prev => prev.map(m => m.id === moduleId ? newModule : m));
  };

  return (
    <div className="flex h-screen w-full bg-[#FBFBFC] text-slate-800 font-sans overflow-hidden">
      {/* Sidebar (Handles History vs Active Chat states) */}
      <ChatSidebar 
        showHistory={showHistory}
        messages={messages} 
        onSendMessage={handleSendMessage} 
        isGenerating={phase === 'generating_points' || phase === 'generating_cases'}
        context={context}
        onClearContext={handleClearContext}
        onStartNewSession={handleStartNewSession}
      />

      {/* Main Workspace (Light Theme) */}
      <main className="flex-1 flex flex-col min-w-0 border-l border-slate-200/80 relative bg-white/50">
        <Workspace 
          phase={showHistory ? 'idle' : phase} 
          modules={modules} 
          onUpdateModule={updateModule}
          onGenerateCases={handleGenerateCases}
          onContextComplete={handleContextComplete}
          isRegenerating={false}
        />
      </main>
    </div>
  );
}
