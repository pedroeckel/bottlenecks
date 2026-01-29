import pandas as pd

def check_required_columns(df: pd.DataFrame) -> bool:
    required_columns = [
        'id_caso',
        'atividade', 
        'timestamp',
        'abreviacao_status',
        'sequenciamento',
        'recurso'
    ]
    
    missing_cols = []
    
    for col in required_columns:
        if col not in df.columns:
            missing_cols.append(col)
    
    if missing_cols:
        return False
    
    return True


def generate_trace_list(
    df: pd.DataFrame,
    case_id_col: str = 'id_caso',
    timestamp_col: str = 'timestamp',
    status_col: str = 'abreviacao_status',
    sequencing_col: str = 'sequenciamento',
) -> pd.DataFrame:

    if df.empty:
        df['trace_list'] = []
        df['trace'] = []
        return df
    
    df = df.copy()

    try:
        df[timestamp_col] = pd.to_datetime(df[timestamp_col])
    except Exception as e:
        raise ValueError(f'Erro ao converter datas: {e}')

    df = df.sort_values([case_id_col, timestamp_col, sequencing_col])

    all_sequences = []
    current_activities = []
    current_case = None
    
    for i in range(len(df)):
        case_id = df[case_id_col].iloc[i]
        activity = df[status_col].iloc[i]

        if case_id == current_case:
            current_activities.append(activity)
        else:
            current_case = case_id
            current_activities = [activity]

        all_sequences.append(current_activities.copy())

    df['trace_list'] = all_sequences
    df['trace'] = df['trace_list'].apply(lambda x: ' -> '.join(x))

    return df


def generate_transitions(
    df: pd.DataFrame,
    case_id_col: str = 'id_caso',
    status_col: str = 'abreviacao_status',
    timestamp_col: str = 'timestamp',
    sequencing_col: str = 'sequenciamento',
) -> pd.DataFrame:
    
    if df.empty:
        df['transicao'] = None
        return df
    
    df = df.copy()
    df[timestamp_col] = pd.to_datetime(df[timestamp_col])
    df = df.sort_values([case_id_col, timestamp_col, sequencing_col])
    next_status = df.groupby(case_id_col)[status_col].shift(-1)
    mask_valid = next_status.notna()
    df['transicao'] = None
    df.loc[mask_valid, 'transicao'] = (
        df.loc[mask_valid, status_col] + ' -> ' + next_status[mask_valid]
    )
    
    return df


def add_time_between_activities(
    df: pd.DataFrame,
    case_id_col: str = 'id_caso',
    timestamp_col: str = 'timestamp',
    sequencing_col: str = 'sequenciamento'
) -> pd.DataFrame:
    
    if df.empty:
        df['tempo_atividade_execucao'] = None
        return df
    
    df = df.copy()
    df[timestamp_col] = pd.to_datetime(df[timestamp_col])
    df = df.sort_values([case_id_col, timestamp_col, sequencing_col])
    next_timestamp = df.groupby(case_id_col)[timestamp_col].shift(-1)
    df['tempo_atividade_execucao'] = (next_timestamp - df[timestamp_col]).dt.total_seconds() / 86400 # em dias
    mask_last = df.groupby(case_id_col).cumcount(ascending=False) == 0
    df.loc[mask_last, 'tempo_atividade_execucao'] = 0
    
    return df


def add_lead_time(
    df: pd.DataFrame,
    case_id_col: str = 'id_caso',
    timestamp_col: str = 'timestamp',
    sequencing_col: str = 'sequenciamento'
) -> pd.DataFrame:
    
    if df.empty:
        df['lead_time'] = None
        return df
    
    df = df.copy()
    df[timestamp_col] = pd.to_datetime(df[timestamp_col])
    df = df.sort_values([case_id_col, timestamp_col, sequencing_col])
    case_start = df.groupby(case_id_col)[timestamp_col].transform('min')
    case_end = df.groupby(case_id_col)[timestamp_col].transform('max')
    df['lead_time'] = (case_end - case_start).dt.total_seconds() / 86400 # em dias

    return df


def add_cumulative_time(
    df: pd.DataFrame,
    case_id_col: str = 'id_caso',
    timestamp_col: str = 'timestamp',
    sequencing_col: str = 'sequenciamento'
) -> pd.DataFrame:
    
    if df.empty:
        df['tempo_acumulado'] = None
        return df
    
    df = df.copy()
    df[timestamp_col] = pd.to_datetime(df[timestamp_col])
    df = df.sort_values([case_id_col, timestamp_col, sequencing_col])
    case_start = df.groupby(case_id_col)[timestamp_col].transform('min')
    df['tempo_acumulado'] = (df[timestamp_col] - case_start).dt.total_seconds() / 86400 # em dias

    return df


def get_grouped_stats(
    df: pd.DataFrame,
    group_col: str,
    time_col: str,
    top_n: int = 30
) -> pd.DataFrame:
    
    if df.empty:
        return pd.DataFrame()
    
    valid_data = df.dropna(subset=[group_col, time_col]).copy()
    if valid_data.empty:
        return pd.DataFrame()
    
    group_stats = (
        valid_data
        .groupby(group_col)
        .agg({
            time_col: ['mean', 'median', 'count']
        })
        .reset_index()
    )

    group_stats.columns = [
        group_col,
        'media_tempo',
        'mediana_tempo',
        'ocorrencias'
    ]

    result = (
        group_stats
        .sort_values('media_tempo', ascending=False)
        .head(top_n)
        .reset_index(drop=True)
    )

    return result

def find_bottlenecks(
    df: pd.DataFrame,
    group_col: str,
    time_col: str,
    min_occurrences: int = 5,
    case_id_col: str = 'id_caso'
) -> pd.DataFrame:

    if df.empty:
        return pd.DataFrame()

    group_stats = df.groupby(group_col).agg(
        tempo_medio=(time_col, 'mean'),
        tempo_mediano=(time_col, 'median'),
        ocorrencias=(group_col, 'count'),
        casos_unicos=(case_id_col, 'nunique'),
    ).reset_index()

    group_stats = group_stats[group_stats['ocorrencias'] >= min_occurrences]
    
    if len(group_stats) < 2:
        return pd.DataFrame()
    
    Q1 = group_stats['tempo_mediano'].quantile(0.25)
    Q3 = group_stats['tempo_mediano'].quantile(0.75)
    IQR = Q3 - Q1

    if IQR == 0:
        return pd.DataFrame()
    
    upper_bound = Q3 + 1.5 * IQR

    mask = group_stats['tempo_medio'] > upper_bound
    result = group_stats[mask].copy()

    if len(result) == 0:
        return pd.DataFrame()

    result['upper_bound'] = upper_bound
    result['impacto (ocorrencias)'] = result['tempo_medio'] * result['ocorrencias']
    result['impacto (casos_unicos)'] = result['tempo_medio'] * result['casos_unicos']

    return result.sort_values('impacto (ocorrencias)', ascending=False)


def get_rework_metrics(
    df: pd.DataFrame,
    case_id_col: str = 'id_caso',
    activity_col:str = 'atividade'
) -> pd.DataFrame:
    
    if df.empty:
        return pd.DataFrame()
    
    counts = df.groupby([case_id_col, activity_col]).size().reset_index(name='frequencia')

    rework_only = counts[counts['frequencia'] > 1]

    if rework_only.empty:
        return pd.DataFrame(columns=[activity_col, 'casos_afetados', 'ocorrencias', 'taxa_retrabalho (%)'])

    cases_with_activity = df.groupby(activity_col)[case_id_col].nunique()

    rework_stats = rework_only.groupby(activity_col).agg(
        casos_afetados=(case_id_col, 'nunique'),
        ocorrencias=('frequencia', 'sum')
    ).reset_index()

    rework_stats = rework_stats.merge(
        cases_with_activity.rename('total_casos').reset_index(),
        on=activity_col,
        how='left'
    )

    rework_stats['taxa_retrabalho (%)'] = (
        rework_stats['casos_afetados'] / rework_stats['total_casos']
    ) * 100
    rework_stats['taxa_retrabalho (%)'] = rework_stats['taxa_retrabalho (%)'].round(2)
    
    column_order = [activity_col, 'total_casos', 'casos_afetados', 'ocorrencias', 'taxa_retrabalho (%)']
    rework_stats = rework_stats[column_order]

    return rework_stats.sort_values('ocorrencias', ascending=False).reset_index(drop=True)


def get_resource_workload(
    df: pd.DataFrame, 
    resource_col: str = 'recurso', 
    time_col: str = 'tempo_atividade_execucao'
) -> pd.DataFrame:

    if df.empty:
        return pd.DataFrame(columns=[resource_col, 'total_tarefas', 'tempo_medio_retencao'])

    workload = df.groupby(resource_col).agg(
        total_tarefas=(resource_col, 'count'),
        tempo_medio_retencao=(time_col, 'mean')
    ).reset_index()
    
    return workload.sort_values('tempo_medio_retencao', ascending=False).reset_index(drop=True)


def remove_instant_activities(
    df: pd.DataFrame,
    time_col: str = 'tempo_atividade_execucao'
) -> pd.DataFrame:
    
    if df.empty:
        return df

    mask = df[time_col] > 0.0007
    df = df[mask].copy()
    
    return df