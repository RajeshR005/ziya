import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import InMemorySaver

from ziya.prompts import cli_system_prompt
from ziya.tools import (
    filter_products,
    get_all_brands,
    get_all_categories,
    get_product_reviews,
    login,
    manage_cart_items,
    one_product_details,
    show_cart,
)

load_dotenv()


def build_cli_agent():
    """Create the CLI shopping agent with the same catalog and cart tools as the web agent."""
    memory = InMemorySaver()
    llm = ChatGroq(
        model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
        timeout=30.0,
        max_retries=2,
    )
    return create_agent(
        llm,
        tools=[
            login,
            get_all_categories,
            get_all_brands,
            filter_products,
            one_product_details,
            get_product_reviews,
            manage_cart_items,
            show_cart,
        ],
        checkpointer=memory,
        system_prompt=cli_system_prompt,
    )


def main():
    agent = build_cli_agent()
    config = {"configurable": {"thread_id": "cli-session"}, "recursion_limit": 12}

    while True:
        qn = input("Enter your Query: ").strip()
        if qn.lower() in {"bye", "exit", "quit"}:
            print("Happy to help again. See ya!")
            break
        if not qn:
            continue
        try:
            result = agent.invoke({"messages": [{"role": "user", "content": qn}]}, config=config)
            print(result["messages"][-1].content)
        except Exception:
            print("I'm having trouble accessing the shopping service right now. Please try again.")


if __name__ == "__main__":
    main()
