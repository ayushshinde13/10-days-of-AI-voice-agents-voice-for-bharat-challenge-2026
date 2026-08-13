import { NextResponse } from 'next/server';
import Database from 'better-sqlite3';
import path from 'path';

export async function GET() {
  try {
    // Determine the path to the SQLite database
    // The Next.js app is in `frontend/`, and the db is in `backend/src/sadie_memory.db`
    const dbPath = path.join(process.cwd(), '..', 'backend', 'src', 'sadie_memory.db');
    
    const db = new Database(dbPath, { readonly: true });
    
    // Create the table if it doesn't exist yet (in case the backend hasn't run)
    // Actually better-sqlite3 with readonly: true will throw if we try to write, 
    // but if the table doesn't exist, the SELECT will throw.
    // Let's catch that and return 0s if the table doesn't exist yet.
    let row;
    try {
      const stmt = db.prepare(`
        SELECT 
          COUNT(*) as total, 
          SUM(CASE WHEN status='success' THEN 1 ELSE 0 END) as successful, 
          SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) as failed 
        FROM call_analytics
      `);
      row = stmt.get();
    } catch (e: any) {
      if (e.message.includes('no such table')) {
        row = { total: 0, successful: 0, failed: 0 };
      } else {
        throw e;
      }
    }
    
    db.close();
    
    return NextResponse.json({
      total: row.total || 0,
      successful: row.successful || 0,
      failed: row.failed || 0,
    });
  } catch (error) {
    console.error('Error fetching analytics:', error);
    return NextResponse.json({ error: 'Failed to fetch analytics' }, { status: 500 });
  }
}
