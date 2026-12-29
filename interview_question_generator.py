from dotenv import load_dotenv
from konlpy.tag import Okt
from langchain.chains import LLMChain
from langchain_community.chat_models import ChatOpenAI
from langchain_core.prompts import PromptTemplate
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
import os
import pandas as pd
import random
import re

class QuestionGenerator:

    def __init__(self):
        load_dotenv()
        df_exp = pd.read_csv("summary_experience_dataset.csv")
        df_new = pd.read_csv("summary_new_dataset.csv")
        df_combined = pd.concat([df_exp['question_text'], df_new['question_text']], ignore_index = True)
        self.df_questions = pd.DataFrame({'question_text': df_combined})
        self.df_questions.to_csv('questions.csv')
        self.okt = Okt()

    def clean_text(self, text):
        text = re.sub(r"[^가-힣\s]", "", text)
        return text.strip()
    
    def tokenize_korean_text(self, text):
        return ' '.join(self.okt.nouns(self.clean_text(text)))
    
    def group_and_extract_questions(self, csv_file_path, num_clusters = 5):
        try:
            df = self.df_questions
        except FileNotFoundError:
            print(f"오류 : '{csv_file_path}' 파일을 찾을 수 없습니다.")
            return {}
        except Exception as e:
            print(e)
            return {}
        if 'question_text' not in df.columns:
            print("오류 : CSV 파일에 'question_text' 컬럼이 없습니다.")
            return {}
        df['processed_question'] = df['question_text'].apply(self.tokenize_korean_text)
        vectorizer = TfidfVectorizer(max_features = 1000, min_df = 5, max_df = 0.8)
        X = vectorizer.fit_transform(df['processed_question'])
        kmeans = KMeans(n_clusters = num_clusters, random_state = 42, n_init = 10)
        df['cluster'] = kmeans.fit_predict(X)
        extracted_questions = {}
        for cluster_id in range(num_clusters):
            cluster_questions = df[df['cluster'] == cluster_id]['question_text'].tolist()
            if cluster_questions:
                extracted_questions[f'Cluster_{cluster_id}'] = random.choice(cluster_questions)
            else:
                extracted_questions[f'Cluster_{cluster_id}'] = "해당 클러스터에 질문이 없습니다."
        return extracted_questions
    
    def get_clustered_dataframe(self, df_source, num_clusters = 7):
        if df_source.empty or 'question_text' not in df_source.columns:
            print("오류 : DataFrame이 비어 있거나, 'question_text' 컬럼이 없습니다.")
            return pd.DataFrame()
        df_copy = df_source.copy()
        df_copy['processed_question'] = df_copy['question_text'].apply(self.tokenize_korean_text)
        vectorizer = TfidfVectorizer(max_features = 2000, min_df = 5, max_df = 0.8)
        X = vectorizer.fit_transform(df_copy['processed_question'])
        kmeans = KMeans(n_clusters = num_clusters, random_state = 42, n_init = 10)
        df_copy['cluster'] = kmeans.fit_predict(X)
        return df_copy
    
    def generate_new_questions_for_cluster(self, cluster_id, clustered_df, llm_model, num_examples = 5, num_to_generate = 3):
        cluster_questions = clustered_df[clustered_df['cluster'] == cluster_id]['question_text'].tolist()
        if not cluster_questions:
            print(f"클러스터 {cluster_id}에 질문이 없습니다. 질문 생성을 건너 뜁니다.")
            return []
        selected_examples = random.sample(cluster_questions, min(len(cluster_questions), num_examples))
        examples_str = "\n- ".join(selected_examples)
        template = """
        당신은 면접 질문 생성 전문가이며, 아래는 특정 유형의 면접 질문 예시입니다.
        이 예시들의 주제, 스타일, 질문의 의도 등을 고려하여 이와 유사한 새로운 면접 질문을 {num_to_generate}개 생성해 주세요.
        각 질문은 한 줄로 작성해 주시고, 번호를 붙여 주세요.

        [면접 질문 예시]
        {examples}

        [새로운 질문 생성]
        """
        prompt = PromptTemplate(input_variables = ["examples", "num_to_generate"], template = template)
        chain = LLMChain(llm = llm_model, prompt = prompt)
        try:
            response = chain.invoke({
                "examples": examples_str,
                "num_to_generate": num_to_generate
            })
            if isinstance(response, dict) and "text" in response:
                generated_text = response["text"].strip()
            elif hasattr(response, "content"):
                generated_text = response.content.strip()
            else:
                generated_text = str(response).strip()
            new_questions = [q.strip() for q in generated_text.split('\n') if q.strip()]
            return new_questions
        except Exception as e:
            print(e)
            return []
        
    def cluster_df(self):
        csv_file_path = 'questions.csv'
        try:
            df_questions = pd.read_csv(csv_file_path)
            if 'question_text' not in df_questions.columns:
                print("오류 : CSV 파일에 'question_text' 컬럼이 없습니다.")
                exit()
            print(f"'{csv_file_path}'에서 {len(df_questions)}개 질문을 로드했습니다.")
        except Exception as e:
            print(e)
            exit()
        num_clusters_to_use = 7
        print(f"\n{num_clusters_to_use}개 클러스터로 질문 군집화 중 ...")
        clustered_data_df = self.get_clustered_dataframe(df_questions, num_clusters = num_clusters_to_use)
        clustered_data_df.to_csv("question_clustered.csv")

    def generate(self):
        csv_file_path = 'question_clustered.csv'
        clustered_data_df = pd.read_csv(csv_file_path)
        if not clustered_data_df.empty:
            if os.getenv("OPENAI_API_KEY") is None:
                print("\n오류 : OPENAI_API_KEY 환경 변수가 설정되지 않았습니다.")
            else:
                llm = ChatOpenAI(model = "gpt-4o", temperature = 0.7, max_tokens = 500)
                all_generated_questions = {}
                num_clusters_to_use = 1
                for cluster_id in range(num_clusters_to_use):
                    generated_q_list = self.generate_new_questions_for_cluster(
                        cluster_id = cluster_id,
                        clustered_df = clustered_data_df,
                        llm_model = llm,
                        num_examples = 1,
                        num_to_generate = 1
                    )
                    if generated_q_list:
                        all_generated_questions[f'Cluster_{cluster_id}'] = generated_q_list
                if all_generated_questions:
                    res = []
                    for cluster_name, questions in all_generated_questions.items():
                        for q in questions:
                            res.append(q)
                    res = [re.sub(r'^\d+\.\s*', '', q) for q in res]
                    return res
                else:
                    print("생성된 질문이 없습니다.")
                    return []
        else:
            print("군집화할 데이터가 없거나 오류가 발생하여 추가 작업을 수행할 수 없습니다.")