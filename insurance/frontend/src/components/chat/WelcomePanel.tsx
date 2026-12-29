import { CustomerServiceOutlined, RightOutlined } from '@ant-design/icons';

const SUGGESTIONS = [
  '30 岁，有医保，每年预算 3000 元，医疗险和重疾险怎么配？',
  '刚出生的宝宝，先配哪几类保险？',
  '我手里有几份旧保单，帮我看看还缺什么保障。',
];

/** 顾问页欢迎态：一句介绍 + 三个建议问题（点击后填入输入框，可再修改） */
export function WelcomePanel({ onPick }: { onPick: (text: string) => void }) {
  return (
    <div className="chat-welcome">
      <span className="chat-welcome__mark">
        <CustomerServiceOutlined />
      </span>
      <h1>你好，我是保险商城智能顾问</h1>
      <p>告诉我你的年龄、职业、预算和关注的保障类型，我会协助你梳理保险方案。</p>
      <div className="chat-welcome__prompts" role="group" aria-label="建议问题">
        {SUGGESTIONS.map((text) => (
          <button key={text} type="button" onClick={() => onPick(text)}>
            <span>{text}</span>
            <RightOutlined />
          </button>
        ))}
      </div>
      <p className="chat-welcome__hint">回复仅供参考，具体保障责任以保险合同条款为准。</p>
    </div>
  );
}
