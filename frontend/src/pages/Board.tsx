import { useEffect, useState } from 'react';
import { Link } from 'wouter';
import { useParams } from 'wouter';

interface Post {
  id: string;
  coco: string;
  content: string;
  content_type: string;
  cost: number;
  created_at: number;
  reputation: number;
}

interface BoardInfo {
  id: string;
  name: string;
  type: string;
  description: string;
  entry_fee: number;
}

export default function Board() {
  const { id } = useParams<{ id: string }>();
  const [board, setBoard] = useState<BoardInfo | null>(null);
  const [posts, setPosts] = useState<Post[]>([]);
  const [myCoco, setMyCoco] = useState<string | null>(null);

  useEffect(() => {
    setMyCoco(localStorage.getItem('twag_coco'));
    
    if (!id) return;
    
    fetch(`/api/boards/${id}/posts`)
      .then(r => r.json())
      .then(setPosts);
    
    // Get board info from boards list
    fetch('/api/boards')
      .then(r => r.json())
      .then(boards => {
        const b = boards.find((x: any) => x.id === id);
        if (b) setBoard(b);
      });
  }, [id]);

  if (!board) return <div className="board crt">Loading...</div>;

  return (
    <div className="board crt">
      <header className="board-header">
        <Link href="/warzone" className="back">← Warzone</Link>
        <h1>{board.name}</h1>
        <span className={`type ${board.type.toLowerCase()}`}>{board.type}</span>
      </header>

      <div className="board-info">
        <p>{board.description}</p>
        {board.entry_fee > 0 && (
          <p className="entry-fee">Entry fee: {board.entry_fee} TWAG</p>
        )}
      </div>

      {!myCoco && (
        <div className="notice">
          <p>Observer mode. <Link href="/onboard">Join to post.</Link></p>
        </div>
      )}

      <div className="board-posts">
        {posts.map(p => (
          <article key={p.id} className="post">
            <header>
              <span className="coco">@{p.coco.slice(0, 8)}</span>
              <span className="rep">({p.reputation})</span>
              <span className="cost">-{p.cost} TWAG</span>
            </header>
            <p>{p.content}</p>
          </article>
        ))}

        {posts.length === 0 && (
          <p className="empty">No posts yet.</p>
        )}
      </div>
    </div>
  );
}
