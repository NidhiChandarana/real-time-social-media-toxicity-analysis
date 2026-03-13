from flask import Flask, render_template, jsonify, request
import matplotlib.pyplot as plt
from visualization import create_temporal_plots, create_toxicity_plots, get_plot_url
import pandas as pd
import psycopg2
from psycopg2.extras import RealDictCursor
import numpy as np

app = Flask(__name__)

def get_db_connection():
    """Create and return a database connection"""
    DATABASE_URL = "postgres://postgres:testpassword@localhost:5432/chan_crawler"
    try:
        return psycopg2.connect(DATABASE_URL)
    except psycopg2.Error as e:
        print(f"Error connecting to database: {e}")
        return None

def get_temporal_data():
    """Get posting patterns with temporal information"""
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            reddit_posts_query = """
            SELECT 
                DATE(created_utc) as date,
                EXTRACT(DOW FROM created_utc) as day_of_week,
                COUNT(*) as post_count
            FROM reddit_posts
            GROUP BY DATE(created_utc), EXTRACT(DOW FROM created_utc)
            ORDER BY date
            """
            
            reddit_comments_query = """
            SELECT 
                DATE(created_utc) as date,
                EXTRACT(DOW FROM created_utc) as day_of_week,
                COUNT(*) as post_count
            FROM reddit_comments
            GROUP BY DATE(created_utc), EXTRACT(DOW FROM created_utc)
            ORDER BY date
            """
            
            chan_query = """
            SELECT 
                DATE(TIMESTAMP 'epoch' + (data->>'time')::bigint * INTERVAL '1 second') as date,
                EXTRACT(DOW FROM TIMESTAMP 'epoch' + (data->>'time')::bigint * INTERVAL '1 second') as day_of_week,
                COUNT(*) as post_count
            FROM posts
            GROUP BY 
                DATE(TIMESTAMP 'epoch' + (data->>'time')::bigint * INTERVAL '1 second'),
                EXTRACT(DOW FROM TIMESTAMP 'epoch' + (data->>'time')::bigint * INTERVAL '1 second')
            ORDER BY date
            """
            
            cur.execute(reddit_posts_query)
            reddit_posts_data = pd.DataFrame(cur.fetchall())
            reddit_posts_data['platform'] = 'Reddit Posts'
            
            cur.execute(reddit_comments_query)
            reddit_comments_data = pd.DataFrame(cur.fetchall())
            reddit_comments_data['platform'] = 'Reddit Comments'
            
            cur.execute(chan_query)
            chan_data = pd.DataFrame(cur.fetchall())
            chan_data['platform'] = '4chan Posts'
            
            df = pd.concat([reddit_posts_data, reddit_comments_data, chan_data])
            df['is_weekend'] = df['day_of_week'].isin([0, 6])
            
            return df


def get_available_communities():
    """Get list of available communities for both platforms"""
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Get Reddit subreddits
            cur.execute("""
                SELECT DISTINCT subreddit
                FROM toxic_reddit
                ORDER BY subreddit
            """)
            subreddits = [row['subreddit'] for row in cur.fetchall()]
            
            # Get 4chan boards
            cur.execute("""
                SELECT DISTINCT board
                FROM toxic_chan
                ORDER BY board
            """)
            boards = [row['board'] for row in cur.fetchall()]
            
    return {'reddit': subreddits, 'chan': boards}


def get_toxicity_data(start_date=None, end_date=None, selected_communities=None):
    """Get toxicity data with filters"""
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            params_reddit = []
            params_chan = []
            
            reddit_query = """
            SELECT 
                subreddit,
                COUNT(CASE WHEN flag = 1 THEN 1 END) as toxic_count,
                COUNT(CASE WHEN flag = -1 THEN 1 END) as non_toxic_count,
                COUNT(*) as total_count,
                MIN(created_utc) as min_date,
                MAX(created_utc) as max_date
            FROM toxic_reddit
            WHERE 1=1
            """
            
            chan_query = """
            SELECT 
                board,
                COUNT(CASE WHEN flag = 1 THEN 1 END) as toxic_count,
                COUNT(CASE WHEN flag = -1 THEN 1 END) as non_toxic_count,
                COUNT(*) as total_count,
                MIN(TIMESTAMP 'epoch' + (data->>'time')::bigint * INTERVAL '1 second') as min_date,
                MAX(TIMESTAMP 'epoch' + (data->>'time')::bigint * INTERVAL '1 second') as max_date
            FROM toxic_chan
            WHERE 1=1
            """
            
            # Add date filters if provided
            if start_date:
                reddit_query += " AND created_utc >= %s"
                chan_query += " AND TIMESTAMP 'epoch' + (data->>'time')::bigint * INTERVAL '1 second' >= %s"
                params_reddit.append(start_date)
                params_chan.append(start_date)
            
            if end_date:
                reddit_query += " AND created_utc <= %s"
                chan_query += " AND TIMESTAMP 'epoch' + (data->>'time')::bigint * INTERVAL '1 second' <= %s"
                params_reddit.append(end_date)
                params_chan.append(end_date)
            
            # Add community filters if provided
            if selected_communities:
                reddit_communities = [c for c in selected_communities if '/' not in c]
                chan_communities = [c.split('/')[-1] for c in selected_communities if '/' in c]
                
                if reddit_communities:
                    reddit_query += " AND subreddit = ANY(%s)"
                    params_reddit.append(reddit_communities)
                
                if chan_communities:
                    chan_query += " AND board = ANY(%s)"
                    params_chan.append(chan_communities)
            
            # Add grouping
            reddit_query += " GROUP BY subreddit ORDER BY total_count DESC LIMIT 10"
            chan_query += " GROUP BY board ORDER BY total_count DESC LIMIT 10"
            
            # Execute queries
            df_list = []
            
            if not selected_communities or any(c for c in selected_communities if '/' not in c):
                cur.execute(reddit_query, params_reddit)
                reddit_data = pd.DataFrame(cur.fetchall())
                if not reddit_data.empty:
                    reddit_data['platform'] = 'Reddit'
                    reddit_data = reddit_data.rename(columns={'subreddit': 'community'})
                    df_list.append(reddit_data)
            
            if not selected_communities or any(c for c in selected_communities if '/' in c):
                cur.execute(chan_query, params_chan)
                chan_data = pd.DataFrame(cur.fetchall())
                if not chan_data.empty:
                    chan_data['platform'] = '4chan'
                    chan_data = chan_data.rename(columns={'board': 'community'})
                    df_list.append(chan_data)
            
            return pd.concat(df_list) if df_list else pd.DataFrame()
        
def get_sentiment_data(start_date=None, end_date=None, selected_communities=None):
    """Get sentiment data with filters"""
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            params_reddit = []
            params_chan = []
            
            chan_query = """
            SELECT 
                overall_sentiment,
                board,
                DATE(TIMESTAMP 'epoch' + (data->>'time')::bigint * INTERVAL '1 second') as post_date
            FROM chan_sentiment
            WHERE overall_sentiment IS NOT NULL
            AND overall_sentiment BETWEEN -1.0 AND 1.0
            """
            
            reddit_query = """
            SELECT 
                overall_sentiment,
                subreddit,
                DATE(created_utc) as post_date
            FROM reddit_sentiment
            WHERE overall_sentiment IS NOT NULL
            AND overall_sentiment BETWEEN -1.0 AND 1.0
            """
            
            # Add date filters
            if start_date:
                chan_query += """ AND DATE(TIMESTAMP 'epoch' + (data->>'time')::bigint * INTERVAL '1 second') >= %s"""
                reddit_query += " AND DATE(created_utc) >= %s"
                params_chan.append(start_date)
                params_reddit.append(start_date)
            
            if end_date:
                chan_query += """ AND DATE(TIMESTAMP 'epoch' + (data->>'time')::bigint * INTERVAL '1 second') <= %s"""
                reddit_query += " AND DATE(created_utc) <= %s"
                params_chan.append(end_date)
                params_reddit.append(end_date)
            
            # Add community filters
            if selected_communities:
                reddit_communities = [c for c in selected_communities if '/' not in c]
                chan_communities = [c.split('/')[-1] for c in selected_communities if '/' in c]
                
                if chan_communities:
                    chan_query += " AND board = ANY(%s)"
                    params_chan.append(chan_communities)
                
                if reddit_communities:
                    reddit_query += " AND subreddit = ANY(%s)"
                    params_reddit.append(reddit_communities)
            
            # Execute queries
            cur.execute(chan_query, params_chan)
            chan_data = pd.DataFrame(cur.fetchall())
            if not chan_data.empty:
                chan_data['platform'] = '4chan'
            
            cur.execute(reddit_query, params_reddit)
            reddit_data = pd.DataFrame(cur.fetchall())
            if not reddit_data.empty:
                reddit_data['platform'] = 'Reddit'
            
            return chan_data, reddit_data

def create_sentiment_plots(chan_data, reddit_data):
    """Create sentiment analysis plots"""
    plt.clf()
    fig = plt.figure(figsize=(15, 10))
    
    # Define bin edges and labels
    bin_edges = [-1.0, -0.8, -0.6, -0.4, -0.2, 0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
    bin_labels = [f'[{bin_edges[i]:.1f}, {bin_edges[i+1]:.1f})' for i in range(len(bin_edges)-1)]
    
    # Calculate distributions
    chan_hist, _ = np.histogram(chan_data['overall_sentiment'], bins=bin_edges)
    reddit_hist, _ = np.histogram(reddit_data['overall_sentiment'], bins=bin_edges)
    
    chan_pct = (chan_hist / len(chan_data)) * 100 if len(chan_data) > 0 else np.zeros_like(chan_hist)
    reddit_pct = (reddit_hist / len(reddit_data)) * 100 if len(reddit_data) > 0 else np.zeros_like(reddit_hist)
    
    # Create bars
    x = np.arange(len(bin_labels))
    width = 0.35
    
    plt.bar(x - width/2, chan_pct, width, label='4chan', color='navy', edgecolor='black')
    plt.bar(x + width/2, reddit_pct, width, label='Reddit', color='lavender', edgecolor='black')
    
    # Customize plot
    plt.xlabel('Sentiment Score Range', fontsize=12)
    plt.ylabel('Percentage of Posts (%)', fontsize=12)
    plt.title('Sentiment Distribution Across Platforms', fontsize=14, pad=20)
    plt.xticks(x, bin_labels, rotation=45, ha='right')
    plt.legend()
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    
    # Add value labels
    for i in x:
        plt.text(i - width/2, chan_pct[i], f'{chan_pct[i]:.1f}%', 
                ha='center', va='bottom', fontsize=8)
        plt.text(i + width/2, reddit_pct[i], f'{reddit_pct[i]:.1f}%',
                ha='center', va='bottom', fontsize=8)
    
    plt.xlim(-0.5, len(bin_labels) - 0.5)
    plt.tight_layout()
    
    return fig

def calculate_sentiment_stats(chan_data, reddit_data):
    """Calculate sentiment statistics"""
    stats = {
        'overview': {
            'total_posts': len(chan_data) + len(reddit_data),
            'total_chan': len(chan_data),
            'total_reddit': len(reddit_data)
        },
        'platform_stats': {
            '4chan': {
                'total_posts': len(chan_data),
                'avg_sentiment': chan_data['overall_sentiment'].mean() if len(chan_data) > 0 else 0,
                'positive_pct': (chan_data['overall_sentiment'] > 0).mean() * 100 if len(chan_data) > 0 else 0,
                'negative_pct': (chan_data['overall_sentiment'] < 0).mean() * 100 if len(chan_data) > 0 else 0,
                'neutral_pct': (chan_data['overall_sentiment'] == 0).mean() * 100 if len(chan_data) > 0 else 0
            },
            'Reddit': {
                'total_posts': len(reddit_data),
                'avg_sentiment': reddit_data['overall_sentiment'].mean() if len(reddit_data) > 0 else 0,
                'positive_pct': (reddit_data['overall_sentiment'] > 0).mean() * 100 if len(reddit_data) > 0 else 0,
                'negative_pct': (reddit_data['overall_sentiment'] < 0).mean() * 100 if len(reddit_data) > 0 else 0,
                'neutral_pct': (reddit_data['overall_sentiment'] == 0).mean() * 100 if len(reddit_data) > 0 else 0
            }
        }
    }
    return stats

def calculate_platform_stats(df):
    """Calculate platform statistics"""
    stats = []
    days = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
    
    for platform in df['platform'].unique():
        platform_data = df[df['platform'] == platform]
        weekday_avg = platform_data[~platform_data['is_weekend']]['post_count'].mean()
        weekend_avg = platform_data[platform_data['is_weekend']]['post_count'].mean()
        
        avg_by_day = platform_data.groupby('day_of_week')['post_count'].mean()
        busiest_day_idx = avg_by_day.idxmax()
        busiest_day_count = avg_by_day.max()
        
        stats.append({
            'platform': platform,
            'weekday_avg': f"{weekday_avg:,.2f}",
            'weekend_avg': f"{weekend_avg:,.2f}",
            'weekend_weekday_ratio': f"{weekend_avg/weekday_avg:.2f}",
            'busiest_day': f"{days[int(busiest_day_idx)]} ({busiest_day_count:,.2f} posts)"
        })
    
    return stats

# Add this function to app.py
def calculate_toxicity_stats(df):
    """Calculate overall toxicity statistics"""
    stats = {
        'total_posts': df['total_count'].sum(),
        'total_toxic': df['toxic_count'].sum(),
        'total_non_toxic': df['non_toxic_count'].sum(),
        'overall_toxic_percentage': (df['toxic_count'].sum() / df['total_count'].sum() * 100).round(2)
    }
    
    # Calculate platform-specific stats
    platform_stats = {}
    for platform in df['platform'].unique():
        platform_df = df[df['platform'] == platform]
        platform_stats[platform] = {
            'total_posts': platform_df['total_count'].sum(),
            'toxic_posts': platform_df['toxic_count'].sum(),
            'non_toxic_posts': platform_df['non_toxic_count'].sum(),
            'toxic_percentage': (platform_df['toxic_count'].sum() / platform_df['total_count'].sum() * 100).round(2)
        }
    
    return stats, platform_stats



@app.route('/')
def home():
    """Home page with links to different analyses"""
    return render_template('home.html')

@app.route('/temporal')
def temporal():
    """Temporal analysis page"""
    temporal_df = get_temporal_data()
    temporal_fig = create_temporal_plots(temporal_df)
    temporal_plot_url = get_plot_url(temporal_fig)
    plt.close(temporal_fig)

    stats = calculate_platform_stats(temporal_df)

    return render_template('temporal.html',
                         temporal_plot_url=temporal_plot_url,
                         stats=stats,
                         all_platforms=temporal_df['platform'].unique())

@app.route('/toxicity')
def toxicity():
    """Toxicity analysis page"""
    # Get filters from request
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    selected_communities = request.args.getlist('communities')
    
    # Get available communities
    communities = get_available_communities()
    
    # Get date range for the filter
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT 
                    MIN(created_utc) as min_date,
                    MAX(created_utc) as max_date
                FROM toxic_reddit
            """)
            reddit_dates = cur.fetchone()
            
            cur.execute("""
                SELECT 
                    MIN(TIMESTAMP 'epoch' + (data->>'time')::bigint * INTERVAL '1 second') as min_date,
                    MAX(TIMESTAMP 'epoch' + (data->>'time')::bigint * INTERVAL '1 second') as max_date
                FROM toxic_chan
            """)
            chan_dates = cur.fetchone()
    
    # Create date_range dictionary
    date_range = {
        'min_date': min(reddit_dates['min_date'], chan_dates['min_date']).strftime('%Y-%m-%d'),
        'max_date': max(reddit_dates['max_date'], chan_dates['max_date']).strftime('%Y-%m-%d'),
        'current_start': start_date or reddit_dates['min_date'].strftime('%Y-%m-%d'),
        'current_end': end_date or reddit_dates['max_date'].strftime('%Y-%m-%d')
    }
    
    # Get toxicity data with filters
    toxicity_df = get_toxicity_data(start_date, end_date, selected_communities)
    toxicity_fig = create_toxicity_plots(toxicity_df)
    toxicity_plot_url = get_plot_url(toxicity_fig)
    plt.close(toxicity_fig)

    # Calculate statistics
    overall_stats, platform_stats = calculate_toxicity_stats(toxicity_df)

    return render_template('toxicity.html',
                         toxicity_plot_url=toxicity_plot_url,
                         date_range=date_range,
                         overall_stats=overall_stats,
                         platform_stats=platform_stats,
                         communities=communities,
                         selected_communities=selected_communities or [])


@app.route('/sentiment')
def sentiment():
    """Sentiment analysis page"""
    # Get filters from request
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    selected_communities = request.args.getlist('communities')
    
    # Get available communities
    communities = get_available_communities()
    
    # Get sentiment data with filters
    chan_data, reddit_data = get_sentiment_data(start_date, end_date, selected_communities)
    
    # Create visualization
    sentiment_fig = create_sentiment_plots(chan_data, reddit_data)
    sentiment_plot_url = get_plot_url(sentiment_fig)
    plt.close(sentiment_fig)
    
    # Calculate statistics
    stats = calculate_sentiment_stats(chan_data, reddit_data)
    
    # Get date range
    with get_db_connection() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT 
                    MIN(created_utc) as min_date,
                    MAX(created_utc) as max_date
                FROM reddit_posts
            """)
            reddit_dates = cur.fetchone()
            
            cur.execute("""
                SELECT 
                    MIN(TIMESTAMP 'epoch' + (data->>'time')::bigint * INTERVAL '1 second') as min_date,
                    MAX(TIMESTAMP 'epoch' + (data->>'time')::bigint * INTERVAL '1 second') as max_date
                FROM posts
            """)
            chan_dates = cur.fetchone()
    
    date_range = {
        'min_date': min(reddit_dates['min_date'], chan_dates['min_date']).strftime('%Y-%m-%d'),
        'max_date': max(reddit_dates['max_date'], chan_dates['max_date']).strftime('%Y-%m-%d'),
        'current_start': start_date or reddit_dates['min_date'].strftime('%Y-%m-%d'),
        'current_end': end_date or reddit_dates['max_date'].strftime('%Y-%m-%d')
    }
    
    return render_template('sentiment.html',
                         sentiment_plot_url=sentiment_plot_url,
                         date_range=date_range,
                         stats=stats,
                         communities=communities,
                         selected_communities=selected_communities or [])

@app.route('/update_plots', methods=['POST'])
def update_plots():
    """Update temporal plots based on selected platforms"""
    selected_platforms = request.json.get('platforms', [])
    if not selected_platforms:
        return jsonify({'error': 'No platforms selected'}), 400
    
    df = get_temporal_data()
    df = df[df['platform'].isin(selected_platforms)]
    
    fig = create_temporal_plots(df)
    plot_url = get_plot_url(fig)
    plt.close(fig)
    
    stats = calculate_platform_stats(df)
    
    return jsonify({
        'plot_url': plot_url,
        'stats': stats
    })

if __name__ == '__main__':
    app.run(debug=True, port=5010)