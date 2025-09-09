import os
import asyncio
from typing import TypedDict, List
from dotenv import load_dotenv
from langchain.prompts import PromptTemplate
from langchain.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END



load_dotenv()
if not os.getenv("OPENAI_API_KEY"):
    raise ValueError("OPENAI_API_KEY not found.")
print("OPENAI_API_KEY loaded:", bool(os.getenv("OPENAI_API_KEY")))

llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)


class AgentState(TypedDict):
    articles: List[dict]
    batch_summaries: List[str]
    grand_summary: str
    classification: str



@tool(return_direct=True)
async def data_miner_tool(input: str = "") -> List[dict]:
    """Scrapes latest health news articles using HealthNewsScraper. Returns a list of dictionaries, each containing 'combined_text' of an article."""
    from scraper_agent import HealthNewsScraper, auto_scrape_agent
    scraper = HealthNewsScraper()
    links = await scraper.run()
    batch_inputs = []
    if links:
        for url in links[0:7]:
            if asyncio.iscoroutinefunction(auto_scrape_agent):
                result = await auto_scrape_agent(url, verbose=True)
            else:
                result = auto_scrape_agent(url, verbose=True)
            if result["success"]:
                batch_inputs.append({"combined_text": result["scraped_data"]})
    return batch_inputs


async def data_miner_agent(state: AgentState) -> AgentState:
    state["articles"] = await data_miner_tool.ainvoke(input="")
    if not state["articles"]:
        print("No articles scraped.")
    return state

summarizer_prompt = PromptTemplate(
    input_variables=["combined_text"],
    template="Summarize this health article in 60-80 words, prioritizing medical advancements, vaccines, or diseases. If non-health-related, note: 'Limited/no health content.'\n\n{combined_text}"    )


async def batch_summarizer_agent(state: AgentState) -> AgentState:
    if not state["articles"]:
        state["batch_summaries"] = []
        return state
    state["batch_summaries"] = []
    for article in state["articles"]:
        messages = summarizer_prompt.format_prompt(combined_text=article["combined_text"]).to_messages()
        summary = (await llm.ainvoke(messages)).content.strip()
        state["batch_summaries"].append(summary)
        print("\n--- Summary ---\n", summary)
    return state

grand_summary_prompt = PromptTemplate(
    input_variables=["batch_summaries"],
    template="Create a ~400-word summary of these health news summaries, focusing on themes and key points, not repeating each summary.\n\n{batch_summaries}"   )


async def grand_summarizer_agent(state: AgentState) -> AgentState:
    if not state["batch_summaries"]:
        state["grand_summary"] = "No summaries to process."
        return state
    summaries_text = "\n\n".join(state["batch_summaries"])
    messages = grand_summary_prompt.format_prompt(batch_summaries=summaries_text).to_messages()
    state["grand_summary"] = (await llm.ainvoke(messages)).content.strip()
    print("\n=== Grand Summary ===\n", state["grand_summary"])
    return state


async def classifier_agent(state: AgentState) -> AgentState:
    if not state["grand_summary"]:
        state["classification"] = "Summary → None"
        return state
    prompt = f"""Classify this summary as 'Actionable' (provides advice/steps) or 'Informative' (research/news only).
Summary: {state["grand_summary"]}
Format: Summary → Category"""
    messages = [{"role": "system", "content": "You classify health news summaries."}, {"role": "user", "content": prompt}]
    state["classification"] = (await llm.ainvoke(messages)).content.strip()
    print("\n=== Classification ===\n", state["classification"])
    return state


workflow = StateGraph(AgentState)
workflow.add_node("data_miner", data_miner_agent)
workflow.add_node("batch_summarizer", batch_summarizer_agent)
workflow.add_node("grand_summarizer", grand_summarizer_agent)
workflow.add_node("classifier", classifier_agent)
workflow.add_edge("data_miner", "batch_summarizer")
workflow.add_edge("batch_summarizer", "grand_summarizer")
workflow.add_edge("grand_summarizer", "classifier")
workflow.add_edge("classifier", END)
workflow.set_entry_point("data_miner")
graph = workflow.compile()

async def main():
    result = await graph.ainvoke({
        "articles": [],
        "batch_summaries": [],
        "grand_summary": "",
        "classification": ""
    })
    return result

if __name__ == "__main__":
    asyncio.run(main())
