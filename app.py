import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from bottleneck_analysis import check_required_columns, generate_transitions, add_time_between_activities, find_bottlenecks, get_grouped_stats, get_resource_workload, get_rework_metrics, remove_instant_activities

st.set_page_config(
    layout="wide"
)

st.title("Análise de Gargalos")

uploaded_file = st.file_uploader("Carregue seu arquivo CSV", type=["csv"])

if uploaded_file:
    df_raw = pd.read_csv(uploaded_file, sep=";")
    if not check_required_columns(df_raw):
        st.error("Colunas obrigatórias ausentes!")
        st.write("Colunas encontradas:", df_raw.columns.tolist())
    else:
        st.success(f"Dados carregados")

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Casos", df_raw["id_caso"].nunique())
        with col2:
            st.metric("Linhas", len(df_raw))
        with col3:
            st.metric("Atividades Únicas", df_raw["atividade"].nunique())

        st.header("Pré-processamento")
        with st.spinner("Processando dados..."):
            df = generate_transitions(df_raw)
            df = add_time_between_activities(df)
            df = remove_instant_activities(df)
        
        st.success("Pré-processamento concluído!")

        with st.expander("Ver dados processados"):
            st.dataframe(df.head(50))
        
        st.header("Análise Agrupada de Performance")

        st.subheader("Atividades")
        activities_grouped = get_grouped_stats(df, "atividade", "tempo_atividade_execucao")

        if not activities_grouped.empty:
            fig = px.bar(
                activities_grouped.head(10),
                x="atividade",
                y=["media_tempo", "mediana_tempo"],
                title="Top Atividades - Média vs Mediana",
                labels={"value": "Tempo (dias)", "variable": "Métrica"},
                barmode="group"
            )
            fig.update_xaxes(tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)
            
            with st.expander("Ver detalhes das atividades"):
                st.dataframe(activities_grouped.sort_values("media_tempo", ascending=False))

        st.subheader("Transições")
        transitions_grouped = get_grouped_stats(df, "transicao", "tempo_atividade_execucao")

        if not transitions_grouped.empty:
            fig = px.bar(
                transitions_grouped.head(10),
                x="transicao",
                y=["media_tempo", "mediana_tempo"],
                title="Top Transições - Média vs Mediana",
                labels={"value": "Tempo (dias)", "variable": "Métrica"},
                barmode="group"
            )
            fig.update_xaxes(tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)
            
            with st.expander("Ver detalhes das transições"):
                st.dataframe(transitions_grouped.sort_values("media_tempo", ascending=False))
                
        st.header("Análises Complementares")

        st.subheader("Análise de Retrabalho")
        
        rework = get_rework_metrics(df)
            
        if not rework.empty:
            
            col1, col2 = st.columns(2)
            
            with col1:
                top_occurrency = rework.head(10)
                fig1 = px.bar(
                    top_occurrency,
                    x="atividade",
                    y="ocorrencias",
                    title="Top Atividades com Mais Ocorrências",
                    labels={"ocorrencias": "Total de Ocorrências"},
                    color="ocorrencias",
                    color_continuous_scale="Blues"
                )
                fig1.update_xaxes(tickangle=-45)
                st.plotly_chart(fig1, use_container_width=True)
            
            with col2:
                top_rate = rework.sort_values('taxa_retrabalho (%)', ascending=False).head(10)
                fig2 = px.bar(
                    top_rate,
                    x="atividade",
                    y="taxa_retrabalho (%)",
                    title="Top Atividades com Maior Taxa de Retrabalho",
                    labels={"taxa_retrabalho (%)": "Taxa de Retrabalho (%)"},
                    color="taxa_retrabalho (%)",
                    color_continuous_scale="Reds"
                )
                fig2.update_xaxes(tickangle=-45)
                st.plotly_chart(fig2, use_container_width=True)
            
            with st.expander("Ver tabela completa de retrabalho"):
                st.dataframe(rework)
        else:
            st.info("Nenhum retrabalho identificado no processo.")

        st.subheader("Análise de Recursos")
        
        workload = get_resource_workload(df)
        if not workload.empty:
            col1, col2 = st.columns(2)
            
            with col1:
                top_volume = workload.sort_values('total_tarefas', ascending=False).head(10)
                fig1 = px.bar(
                    top_volume,
                    x="recurso",
                    y="total_tarefas",
                    title="Top Recursos com Mais Tarefas",
                    labels={"total_tarefas": "Total de Tarefas"},
                    color="total_tarefas",
                    color_continuous_scale="Blues"
                )
                fig1.update_xaxes(tickangle=-45)
                st.plotly_chart(fig1, use_container_width=True)
            
            with col2:
                top_time = workload.head(10)
                fig2 = px.bar(
                    top_time,
                    x="recurso",
                    y="tempo_medio_retencao",
                    title="Top Recursos com Maior Tempo Médio",
                    labels={"tempo_medio_retencao": "Tempo Médio (dias)"},
                    color="tempo_medio_retencao",
                    color_continuous_scale="Reds"
                )
                fig2.update_xaxes(tickangle=-45)
                st.plotly_chart(fig2, use_container_width=True)
            
            with st.expander("Ver tabela completa de recursos"):
                st.dataframe(workload)
        else:
            st.warning("Não foi possível calcular a carga de recursos.")
        st.header("Identificação de Gargalos")
        
        col1, col2 = st.columns(2)
        with col1:
            group_col = st.selectbox(
                "Selecione a coluna para análise:",
                ["Atividade", "Transição"]
            )
        with col2:
            min_occurrences = st.number_input(
                "Mínimo de ocorrências:",
                min_value=3,
                value=5,
                step=1
            )

        if group_col == "Atividade":
            group_col = "atividade"
        else:
            group_col = "transicao"

        time_col = "tempo_atividade_execucao"

        if st.button("Executar Análise", type="primary"):
            with st.spinner("Identificando gargalos..."):
                result = find_bottlenecks(df, group_col, time_col, min_occurrences)
            
            if not result.empty:
                st.success(f"Encontrados {len(result)} gargalos")
                
                top_occurrences = result.sort_values('impacto (ocorrencias)', ascending=False).head(10)
                top_cases = result.sort_values('impacto (casos_unicos)', ascending=False).head(10)
                
                chart_col1, chart_col2 = st.columns(2)
                
                with chart_col1:
                    fig_occurrences = px.bar(
                        top_occurrences,
                        x=group_col,
                        y="impacto (ocorrencias)",
                        title=f"Top Impacto por Ocorrências",
                        labels={
                            group_col: group_col.capitalize(),
                            "impacto (ocorrencias)": "Impacto (ocorrências)"
                        },
                        color="impacto (ocorrencias)",
                        color_continuous_scale="blues"
                    )
                    fig_occurrences.update_layout(
                        xaxis_tickangle=-45,
                        height=400
                    )
                    st.plotly_chart(fig_occurrences, use_container_width=True)
                
                with chart_col2:
                    fig_cases = px.bar(
                        top_cases,
                        x=group_col,
                        y="impacto (casos_unicos)",
                        title=f"Top Impacto por Casos Únicos",
                        labels={
                            group_col: group_col.capitalize(),
                            "impacto (casos_unicos)": "Impacto (casos únicos)"
                        },
                        color="impacto (casos_unicos)",
                        color_continuous_scale="reds"
                    )
                    fig_cases.update_layout(
                        xaxis_tickangle=-45,
                        height=400
                    )
                    st.plotly_chart(fig_cases, use_container_width=True)

                st.subheader("Resultados Detalhados")
                st.dataframe(result)


                
            else:
                st.warning("Nenhum gargalo encontrado.")
                st.info('Tente reduzir o "Mínimo de ocorrências" ou analisar outra coluna.')



else:
    st.info("Faça upload de um arquivo CSV para começar a análise.")