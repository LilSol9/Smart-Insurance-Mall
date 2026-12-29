import { DeleteOutlined, EditOutlined, MessageOutlined, PlusOutlined } from '@ant-design/icons';
import { Empty, Popconfirm, Spin } from 'antd';

import type { ChatThread } from '../types';
import { formatThreadTime } from './chat/planUtils';

interface ThreadRailProps {
  threads: ChatThread[];
  activeThreadId: string | null;
  loading: boolean;
  onNew: () => void;
  onOpen: (threadId: string) => void;
  onRename: (thread: ChatThread) => void;
  onDelete: (threadId: string) => void;
}

/** 顾问页左侧会话栏：新建咨询在顶部，会话列表，重命名 / 删除在 hover 时显示；≤960 变成顶部横向条 */
export function ThreadRail({
  threads,
  activeThreadId,
  loading,
  onNew,
  onOpen,
  onRename,
  onDelete,
}: ThreadRailProps) {
  return (
    <aside className="thread-rail" aria-label="咨询记录">
      <div className="thread-rail__head">
        <span className="thread-rail__label">咨询记录</span>
        <button className="thread-new" type="button" onClick={onNew}>
          <PlusOutlined /> 新建咨询
        </button>
      </div>

      <div className="thread-rail__list">
        {loading ? (
          <div className="thread-rail__state">
            <Spin />
          </div>
        ) : threads.length === 0 ? (
          <div className="thread-rail__state">
            <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无会话" />
          </div>
        ) : (
          threads.map((thread) => {
            const active = thread.id === activeThreadId;
            return (
              <div className={active ? 'thread-item is-active' : 'thread-item'} key={thread.id}>
                <button
                  className="thread-item__main"
                  type="button"
                  onClick={() => onOpen(thread.id)}
                >
                  <MessageOutlined />
                  <span className="thread-text">
                    <strong title={thread.title}>{thread.title}</strong>
                    <small>{formatThreadTime(thread.created_at)}</small>
                  </span>
                </button>
                <div className="thread-actions">
                  <button
                    className="icon-btn"
                    type="button"
                    aria-label="重命名会话"
                    title="重命名"
                    onClick={() => onRename(thread)}
                  >
                    <EditOutlined />
                  </button>
                  <Popconfirm
                    title="删除会话"
                    description="删除后会同时清理该会话的历史状态。"
                    okText="删除"
                    cancelText="取消"
                    onConfirm={() => onDelete(thread.id)}
                  >
                    <button
                      className="icon-btn icon-btn--danger"
                      type="button"
                      aria-label="删除会话"
                      title="删除"
                    >
                      <DeleteOutlined />
                    </button>
                  </Popconfirm>
                </div>
              </div>
            );
          })
        )}
      </div>
    </aside>
  );
}
