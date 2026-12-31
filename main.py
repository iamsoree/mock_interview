from audio_analisys import RealtimeAudioAnalyzer
from interview_question_generator import QuestionGenerator
from job_crawling import JobCrawler
from sentence_analisys import SentenceAnalyzer
from video_analisys import VideoAnalyzer
import base64
import cv2
import numpy as np
import re
import threading

job_crawler = None
question_generator = None
is_running = False
video_analyzer = None
audio_analyzer = None
audio_thread = None
video_thread = None

sentence_analyzer = SentenceAnalyzer()

def job_crawling(url):

    global job_crawler
    global question_generator

    job_crawler = JobCrawler()
    question_generator = QuestionGenerator()

    job_text = job_crawler.extract_wanted_job_text_selenium(url)
    if not job_text:
        print("채용 공고 내용을 찾지 못 했습니다.")
        return

    questions = []
    crawl_questions = job_crawler.generate_interview_questions(job_text)
    crawl_questions = job_crawler.extract_text(crawl_questions)
    gen_questions = question_generator.generate()
    questions.extend(crawl_questions[:min(2, len(crawl_questions))])
    questions.extend(gen_questions[:min(1, len(gen_questions))])
    print("\n예상 면접 질문 :")
    print(questions)

    answers = job_crawler.generate_interview_answers(questions)
    answers = job_crawler.extract_text(answers)
    print("\n예상 면접 답변 :")
    print(answers)

    return {"questions": questions, "answers": answers}

def run_audio():
    global audio_analyzer
    print("[run_audio] 호출.")
    audio_analyzer = RealtimeAudioAnalyzer()
    print("[run_audio] audio_analyzer 인스턴스 생성.")
    threading.Thread(target = audio_analyzer.start, daemon = True).start()

def run_video():
    global video_analyzer
    video_analyzer = VideoAnalyzer()
    video_analyzer.start()

def start_recognition():

    global is_running, audio_thread, video_thread

    if not is_running:
        is_running = True
        audio_thread = threading.Thread(target = run_audio, daemon = False)
        video_thread = threading.Thread(target = run_video, daemon = False)
        audio_thread.start()
        video_thread.start()
        return {"status": "Recognition started."}
    
    else: return {"status": "Already running."}

def stop_recognition():

    global is_running, audio_analyzer, video_analyzer, audio_thread, video_thread

    print(f"[stop_recognition] audio_analyzer : {audio_analyzer}")

    if is_running:

        if audio_analyzer:
            audio_analyzer.stop()
            result = audio_analyzer.save_results()
            audio_analyzer = None

        else: result = {"interview": []} 

        if video_analyzer:
            video_analyzer.stop()
            video_analyzer = None

        if audio_thread:
            audio_thread.join()
            audio_thread = None

        if video_thread:
            video_thread.join()
            video_thread = None

        is_running = False

        return result
    
    else: return {"status": "Not running."}

def decode_base64_image(base64_str):
    base64_str = re.sub("^data:image/.+;base64,", "", base64_str)
    img_data = base64.b64decode(base64_str)
    nparr = np.frombuffer(img_data, np.uint8)
    return cv2.imdecode(nparr, cv2.IMREAD_COLOR)

def user_style(answer):
    return sentence_analyzer.analyze_user_style(answer)

def eval_answer(question, answer):
    return sentence_analyzer.evaluate_answer(question, answer)

def get_video_analyzer():
    global video_analyzer
    return video_analyzer

def get_audio_analyzer():
    global audio_analyzer
    return audio_analyzer

if __name__ == "__main__":
    start_recognition()