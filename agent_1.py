import os
import csv
from typing import Dict, List
import time
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def save_batch_summary(batch_number, summary, output_file):
    with open(output_file, "a", encoding="utf-8") as f:
        f.write(f"=== Batch {batch_number} Summary ===\n")
        f.write(summary + "\n")
        f.write("="*100 + "\n\n")


def summarize_with_llm(text, target_length=60):
    try:
        prompt = (
            f"Summarize the following text, prioritizing health-related content (e.g., medical advancements, vaccines, diseases). "
            f"If non-health-related, provide a general summary and note: 'Limited/no health content.' "
            f"\n{text}"   )
        
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are a helpful assistant that summarizes text concisely to 60-80 words, with a focus on health-related information."},
                {"role": "user", "content": prompt}   ],
            max_tokens=170,
            temperature=0.5   )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"Error summarizing text: {str(e)}"


def grand_summary_with_llm(text, target_length=400):
    try:
        prompt = (
            f"Create a comprehensive summary of the following batch summaries "
            f"in around {target_length} words. Focus on overall themes, key points, "
            f"and insights rather than repeating each batch individually.\n\n{text}"   )
        response = client.chat.completions.create(
            model="gpt-4",  
            messages=[{"role": "user", "content": prompt}],
            max_tokens=250,  
            temperature=0.7  )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"Error generating grand summary: {str(e)}"


def csv_summary_agent(
    csv_file: str = r"central_folder\scraped_data.csv",
    batch_size: int = 5,
    verbose: bool = False,
    output_file: str = r"summaries.txt"
) -> Dict:
    start_total = time.time()  
    if not os.path.isfile(csv_file):
        if verbose:
            print(f"Error: {csv_file} does not exist.")
        return {'success': False, 'summaries': [], 'reason': 'CSV file not found'}

    batch_summaries = []
    batch_write_times = []  

    try:
        start_csv = time.time()
        with open(csv_file, mode='r', encoding='utf-8') as file:
            reader = csv.DictReader(file)
            if 'scraped_data' not in reader.fieldnames:
                if verbose:
                    print("Error: CSV must have 'scraped_data' column.")
                return {'success': False, 'summaries': [], 'reason': 'Invalid CSV format'}

            current_batch = []
            batch_count = 0

            for row in reader:
                current_batch.append(row['scraped_data'])
                if len(current_batch) >= batch_size:
                    batch_count += 1
                    if verbose:
                        print(f"Preparing batch {batch_count} with {len(current_batch)} articles.")
                    combined_text = "\n\n".join(f"Article {i+1}: {text[:1000]}" for i, text in enumerate(current_batch))  # Truncate for speed
               
                    start_batch = time.time()
                    summary = summarize_with_llm(combined_text, target_length=175)
                    batch_summaries.append(summary)
                    batch_time = time.time() - start_batch
                    if verbose:
                        print(f"Batch {batch_count} summarization took {batch_time:.2f} seconds.")
                        print(f"Batch {batch_count} summary generated: {summary[:50]}...")
     
                    start_write = time.time()
                    save_batch_summary(batch_count, summary, output_file)
                    batch_write_times.append(time.time() - start_write)
                    if verbose:
                        print(f"Batch {batch_count} file write took {batch_write_times[-1]:.2f} seconds.")
                    current_batch = []

            if current_batch:
                batch_count += 1
                if verbose:
                    print(f"Preparing final batch {batch_count} with {len(current_batch)} articles.")
                combined_text = "\n\n".join(f"Article {i+1}: {text[:1000]}" for i, text in enumerate(current_batch))
                start_batch = time.time()
                summary = summarize_with_llm(combined_text, target_length=175)
                batch_summaries.append(summary)
                batch_time = time.time() - start_batch
                if verbose:
                    print(f"Final batch {batch_count} summarization took {batch_time:.2f} seconds.")
                    print(f"Final batch {batch_count} summary generated: {summary[:50]}...")
                start_write = time.time()
                save_batch_summary(batch_count, summary, output_file)
                batch_write_times.append(time.time() - start_write)
                if verbose:
                    print(f"Final batch {batch_count} file write took {batch_write_times[-1]:.2f} seconds.")
        csv_time = time.time() - start_csv
        if verbose:
            print(f"CSV reading and batch preparation took {csv_time:.2f} seconds.")


        start_grand = time.time()
        if verbose:
            print("Generating grand summary of all batch summaries...")
        combined_batches = "\n\n".join(f"Batch {i+1} Summary: {text}" for i, text in enumerate(batch_summaries))
        grand_summary = grand_summary_with_llm(combined_batches, target_length=400)
        grand_time = time.time() - start_grand
        if verbose:
            print(f"Grand summary generation took {grand_time:.2f} seconds.")

        start_write = time.time()
        with open(output_file, "a", encoding="utf-8") as f:
            f.write("=== Grand Summary (All Batches) ===\n")
            f.write(grand_summary + "\n")
            f.write("="*100 + "\n\n")
        grand_write_time = time.time() - start_write
        if verbose:
            print(f"Grand summary file write took {grand_write_time:.2f} seconds.")

        total_time = time.time() - start_total
        if verbose:
            print(f"Total execution time: {total_time:.2f} seconds.")

        return {
            'success': True,
            'summaries': batch_summaries,
            'grand_summary': grand_summary,
            'method': 'csv_summary_agent_batch',
            'timings': {
                'csv_reading': csv_time,
                'batch_summarization': sum(batch_time for _ in batch_summaries),  
                'batch_write_times': batch_write_times,
                'grand_summary': grand_time,
                'grand_write': grand_write_time,
                'total': total_time
            }
        }

    except Exception as e:
        total_time = time.time() - start_total
        if verbose:
            print(f"Error processing CSV: {e}")
            print(f"Total execution time (failed): {total_time:.2f} seconds.")
        return {'success': False, 'summaries': [], 'reason': str(e), 'timings': {'total': total_time}}




if __name__ == "__main__":
    start_script = time.time()
    result = csv_summary_agent(verbose=True)
    script_time = time.time() - start_script
    if result['success']:
        print("Summaries generated:")
        for summary in result['summaries']:
            print(f"Summary: {summary}\n")
        print(f"Timings: {result['timings']}")
    print(f"Total script execution time: {script_time:.2f} seconds.")

























# import os
# import csv
# from typing import Dict, List
# import asyncio
# import time
# from openai import AsyncOpenAI
# from dotenv import load_dotenv
# from tenacity import retry, stop_after_attempt, wait_exponential

# load_dotenv()

# client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
# async def summarize_with_llm(text: str, target_length: int = 60) -> str:
#     try:
#         prompt = (
#             f"Summarize the following text, prioritizing health-related content (e.g., medical advancements, vaccines, diseases). "
#             f"If non-health-related, provide a general summary and note: 'Limited/no health content.' "
#             f"\n{text}"
#         )
#         response = await client.chat.completions.create(
#             model="gpt-4o-mini",
#             messages=[
#                 {"role": "system", "content": "You are a helpful assistant that summarizes text concisely to 60-80 words, with a focus on health-related information."},
#                 {"role": "user", "content": prompt}
#             ],
#             max_tokens=100,
#             temperature=0.5
#         )
#         return response.choices[0].message.content.strip()
#     except Exception as e:
#         return f"Error summarizing text: {str(e)}"

# @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
# async def grand_summary_with_llm(text: str, target_length: int = 400) -> str:
#     try:
#         prompt = (
#             f"Create a comprehensive summary of the following batch summaries "
#             f"in around {target_length} words. Focus on overall themes, key points, "
#             f"and insights rather than repeating each batch individually.\n\n{text}"
#         )
#         response = await client.chat.completions.create(
#             model="gpt-4o-mini",
#             messages=[{"role": "user", "content": prompt}],
#             max_tokens=250,
#             temperature=0.7
#         )
#         return response.choices[0].message.content.strip()
#     except Exception as e:
#         return f"Error generating grand summary: {str(e)}"

# async def csv_summary_agent(
#     csv_file: str = r"central_folder\scraped_data.csv",
#     batch_size: int = 10,
#     verbose: bool = False,
#     output_file: str = r"summaries.txt"
# ) -> Dict:
#     start_total = time.time()  # Start timing for the entire function
#     if not os.path.isfile(csv_file):
#         if verbose:
#             print(f"Error: {csv_file} does not exist.")
#         return {'success': False, 'summaries': [], 'reason': 'CSV file not found'}

#     batch_summaries = []
#     output_buffer = []
#     batch_texts = []
#     current_batch = []
#     batch_count = 0

#     try:
#         # Time CSV reading
#         start_csv = time.time()
#         with open(csv_file, mode='r', encoding='utf-8') as file:
#             reader = csv.DictReader(file)
#             if 'scraped_data' not in reader.fieldnames:
#                 if verbose:
#                     print("Error: CSV must have 'scraped_data' column.")
#                 return {'success': False, 'summaries': [], 'reason': 'Invalid CSV format'}

#             for row in reader:
#                 current_batch.append(row['scraped_data'])
#                 if len(current_batch) >= batch_size:
#                     batch_count += 1
#                     if verbose:
#                         print(f"Preparing batch {batch_count} with {len(current_batch)} articles.")
#                     combined_text = "\n\n".join(f"Article {i+1}: {text[:1000]}" for i, text in enumerate(current_batch))
#                     batch_texts.append((batch_count, combined_text))
#                     current_batch = []

#             if current_batch:
#                 batch_count += 1
#                 if verbose:
#                     print(f"Preparing final batch {batch_count} with {len(current_batch)} articles.")
#                 combined_text = "\n\n".join(f"Article {i+1}: {text[:1000]}" for i, text in enumerate(current_batch))
#                 batch_texts.append((batch_count, combined_text))
#         csv_time = time.time() - start_csv
#         if verbose:
#             print(f"CSV reading and batch preparation took {csv_time:.2f} seconds.")

#         # Time batch summarization
#         start_batch = time.time()
#         async def process_batch(batch_num: int, text: str) -> str:
#             if verbose:
#                 print(f"Processing batch {batch_num}...")
#             summary = await summarize_with_llm(text, target_length=175)
#             output_buffer.append(f"=== Batch {batch_num} Summary ===\n{summary}\n{'='*100}\n\n")
#             return summary

#         tasks = [process_batch(num, text) for num, text in batch_texts]
#         batch_summaries = await asyncio.gather(*tasks, return_exceptions=True)

#         # Check for errors in batch summaries
#         for i, summary in enumerate(batch_summaries):
#             if isinstance(summary, Exception):
#                 if verbose:
#                     print(f"Error in batch {i+1}: {str(summary)}")
#                 batch_summaries[i] = f"Error summarizing batch {i+1}: {str(summary)}"
#         batch_time = time.time() - start_batch
#         if verbose:
#             print(f"Batch summarization took {batch_time:.2f} seconds.")

#         # Time grand summary
#         start_grand = time.time()
#         if verbose:
#             print("Generating grand summary of all batch summaries...")
#         combined_batches = "\n\n".join(f"Batch {i+1} Summary: {text}" for i, text in enumerate(batch_summaries))
#         grand_summary = await grand_summary_with_llm(combined_batches, target_length=400)
#         output_buffer.append(f"=== Grand Summary (All Batches) ===\n{grand_summary}\n{'='*100}\n\n")
#         grand_time = time.time() - start_grand
#         if verbose:
#             print(f"Grand summary generation took {grand_time:.2f} seconds.")

#         # Time file writing
#         start_write = time.time()
#         with open(output_file, "w", encoding="utf-8") as f:
#             f.write("".join(output_buffer))
#         write_time = time.time() - start_write
#         if verbose:
#             print(f"File writing took {write_time:.2f} seconds.")

#         total_time = time.time() - start_total
#         if verbose:
#             print(f"Total execution time: {total_time:.2f} seconds.")

#         return {
#             'success': True,
#             'summaries': batch_summaries,
#             'grand_summary': grand_summary,
#             'method': 'csv_summary_agent_batch',
#             'timings': {
#                 'csv_reading': csv_time,
#                 'batch_summarization': batch_time,
#                 'grand_summary': grand_time,
#                 'file_writing': write_time,
#                 'total': total_time
#             }
#         }

#     except Exception as e:
#         total_time = time.time() - start_total
#         if verbose:
#             print(f"Error processing CSV: {e}")
#             print(f"Total execution time (failed): {total_time:.2f} seconds.")
#         return {'success': False, 'summaries': [], 'reason': str(e), 'timings': {'total': total_time}}

# if __name__ == "__main__":
#     async def main():
#         start_script = time.time()
#         result = await csv_summary_agent(verbose=True)
#         script_time = time.time() - start_script
#         if result['success']:
#             print("Summaries generated:")
#             for summary in result['summaries']:
#                 print(f"Summary: {summary}\n")
#             print(f"Timings: {result['timings']}")
#         print(f"Total script execution time: {script_time:.2f} seconds.")

#     asyncio.run(main())