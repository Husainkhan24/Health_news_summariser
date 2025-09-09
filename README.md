<<<<<<< HEAD
# Health_news_summariser
=======
# Health News Multi-Agent Workflow

## Overview
This project is a **multi-agent system** built with LangChain and LangGraph for processing health news articles.  
It follows a **sequential pipeline** where each agent performs a specific task.

## Workflow
1. **Data Miner Agent**  
   Scrapes health news articles using the Health News Scraper (Google + RSS).

2. **Batch Summarizer Agent**  
   Generates short summaries (60–80 words) for each article.

3. **Grand Summarizer Agent**  
   Combines all summaries into one ~400-word coherent summary.

4. **Classifier Agent**  
   Labels the grand summary as:
   - **Actionable** → provides advice/steps.  
   - **Informative** → research/news only.

## Why Sequential Pipeline?
- Each stage depends on the output of the previous one.  
- Ensures clarity, efficiency, and easy debugging.  
- Ideal for linear workflows like scraping → summarizing → classifying.

## Setup
1. Clone the repo:
   ```bash
   git clone https://github.com/your-username/health-news-workflow.git
   cd health-news-workflow
>>>>>>> 5f62bde (Initial commit: health news multi-agent workflow)
