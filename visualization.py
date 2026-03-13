import io
import base64
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

def get_plot_url(fig):
    """Convert matplotlib figure to base64 string"""
    buf = io.BytesIO()
    fig.savefig(buf, format='png', bbox_inches='tight', dpi=300)
    buf.seek(0)
    return base64.b64encode(buf.getvalue()).decode()

def create_temporal_plots(df):
    """Create temporal analysis plots"""
    # Clear any existing plots
    plt.clf()
    
    fig = plt.figure(figsize=(15, 12))
    
    # Plot 1: Daily averages by platform
    ax1 = fig.add_subplot(211)
    avg_by_day = df.groupby(['platform', 'day_of_week'])['post_count'].mean().reset_index()
    days = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
    
    platforms = df['platform'].unique()
    colors = plt.cm.Set3(np.linspace(0, 1, len(platforms)))
    
    for platform, color in zip(platforms, colors):
        platform_data = avg_by_day[avg_by_day['platform'] == platform]
        ax1.plot(platform_data['day_of_week'], platform_data['post_count'], 
                marker='o', label=platform, linewidth=2, color=color)
    
    ax1.set_title('Average Daily Post Volume by Platform', fontsize=14, pad=20)
    ax1.set_xlabel('Day of Week', fontsize=12)
    ax1.set_ylabel('Average Number of Posts', fontsize=12)
    ax1.set_xticks(range(7))
    ax1.set_xticklabels(days)
    ax1.grid(True, linestyle='--', alpha=0.7)
    ax1.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
    
    # Add weekend shading
    ax1.axvspan(-0.5, 0.5, alpha=0.2, color='gray', label='Weekend')
    ax1.axvspan(5.5, 6.5, alpha=0.2, color='gray')
    
    # Plot 2: Weekend vs Weekday comparison
    ax2 = fig.add_subplot(212)
    weekend_stats = df.groupby(['platform', 'is_weekend'])['post_count'].agg(
        ['mean', 'std', 'count']).reset_index()
    
    x = np.arange(len(platforms))
    width = 0.35
    
    weekday_data = weekend_stats[~weekend_stats['is_weekend']]
    weekend_data = weekend_stats[weekend_stats['is_weekend']]
    
    ax2.bar(x - width/2, weekday_data['mean'], width, label='Weekdays', color='lightblue',
            yerr=weekday_data['std']/np.sqrt(weekday_data['count']), capsize=5)
    ax2.bar(x + width/2, weekend_data['mean'], width, label='Weekends', color='lightgreen',
            yerr=weekend_data['std']/np.sqrt(weekend_data['count']), capsize=5)
    
    ax2.set_title('Average Post Volume: Weekdays vs Weekends', fontsize=14, pad=20)
    ax2.set_xlabel('Platform', fontsize=12)
    ax2.set_ylabel('Average Number of Posts', fontsize=12)
    ax2.set_xticks(x)
    ax2.set_xticklabels(platforms, rotation=45, ha='right')
    ax2.grid(True, axis='y', linestyle='--', alpha=0.7)
    ax2.legend()
    
    # Add value labels on bars
    for i, v in enumerate(weekday_data['mean']):
        ax2.text(i - width/2, v, f'{v:,.0f}', ha='center', va='bottom')
    for i, v in enumerate(weekend_data['mean']):
        ax2.text(i + width/2, v, f'{v:,.0f}', ha='center', va='bottom')
    
    plt.tight_layout()
    return fig

def create_toxicity_plots(df):
    """Create toxicity analysis plots"""
    # Clear any existing plots
    plt.clf()
    
    # Calculate percentages
    df['toxic_percentage'] = (df['toxic_count'] / df['total_count'] * 100).round(2)
    df['non_toxic_percentage'] = (df['non_toxic_count'] / df['total_count'] * 100).round(2)
    
    # Create main figure
    fig = plt.figure(figsize=(15, 10))
    
    # Create stacked bars
    x = np.arange(len(df))
    plt.bar(x, df['non_toxic_percentage'], label='Non-Toxic', color='lightgreen')
    plt.bar(x, df['toxic_percentage'], bottom=df['non_toxic_percentage'], 
            label='Toxic', color='salmon')
    
    # Customize plot
    plt.title('Toxicity Distribution Across Platforms', fontsize=14, pad=20)
    plt.xlabel('Community', fontsize=12)
    plt.ylabel('Percentage', fontsize=12)
    plt.grid(True, axis='y', linestyle='--', alpha=0.7)
    plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
    
    # Add platform separator and labels
    reddit_mask = df['platform'] == 'Reddit'
    chan_mask = df['platform'] == '4chan'
    
    if any(reddit_mask) and any(chan_mask):
        plt.axvline(x=sum(reddit_mask) - 0.5, color='black', linestyle='--', alpha=0.5)
    
    plt.xticks(x, df['community'], rotation=45, ha='right')
    
    # Add percentage labels
    for i in range(len(df)):
        # Non-toxic percentage
        plt.text(i, df['non_toxic_percentage'].iloc[i]/2,
                f"{df['non_toxic_percentage'].iloc[i]:.1f}%\n({df['non_toxic_count'].iloc[i]:,})",
                ha='center', va='center')
        # Toxic percentage
        plt.text(i, df['non_toxic_percentage'].iloc[i] + df['toxic_percentage'].iloc[i]/2,
                f"{df['toxic_percentage'].iloc[i]:.1f}%\n({df['toxic_count'].iloc[i]:,})",
                ha='center', va='center')
    
    if any(reddit_mask):
        plt.text(sum(reddit_mask)/2 - 0.5, 105, 'Reddit',
                ha='center', va='bottom', fontsize=12, fontweight='bold')
    if any(chan_mask):
        plt.text(sum(reddit_mask) + sum(chan_mask)/2 - 0.5, 105, '4chan',
                ha='center', va='bottom', fontsize=12, fontweight='bold')
    
    plt.ylim(0, 110)
    plt.tight_layout()
    return fig