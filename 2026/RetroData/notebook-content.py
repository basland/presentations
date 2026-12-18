# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {
# META     "lakehouse": {
# META       "default_lakehouse": "xxxxx",
# META       "default_lakehouse_name": "xxxxx",
# META       "default_lakehouse_workspace_id": "xxxxx",
# META       "known_lakehouses": [
# META         {
# META           "id": "xxxxx"
# META         }
# META       ]
# META     },
# META     "environment": {
# META       "environmentId": "xxxxx",
# META       "workspaceId": "xxxxx"
# META     }
# META   }
# META }

# PARAMETERS CELL ********************

#Parameters
current_datetime = "2026-09-25 10:37:01"
target_table_name = "dimWorker"
business_key_columns = "UserId"
partition_columns = ""

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

# Process String Parameters back into lists because Microsoft doesn't yet support array passtrough
business_key_columns = business_key_columns.split(",")
if partition_columns:
    partition_columns = partition_columns.split(",")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

import kdf.gold as gold

GOLD_TABLE_LOCATION = f'Tables/gold/{target_table_name}'

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# # Mapping

# CELL ********************

df_mapping = spark.sql(f"""
with work_users as (
    select *
    from (
        select
            u.*,
            row_number() over (partition by lower(u.userid) order by u.Sys_IsDeleted, u.recid desc) as rn
        from silver.d365_whsworkuser u
        where 1=1
            and u.Sys_IsActive = 1
            and lower(u.dataareaid) = 'xxxxx' --redacted for publication
    )
    where rn = 1
),

work_line_users as (
    -- Distinct user ids on work lines, case-insensitive
    select distinct
        lower(l.userid)         as UserId
    from silver.d365_whsworkline l
    where 1=1
        and l.Sys_IsActive = 1
        and lower(l.dataareaid) = 'xxxxx'
        and coalesce(l.userid, '') <> ''
)

select
    coalesce(lower(t.userid), wl.UserId)                    as UserId,
    t.username                                              as UserName,
    coalesce(nullif(t.username, ''), upper(coalesce(t.userid, wl.UserId)))
                                                            as WorkerName,
    dpt.name                                                as HrWorkerName,
    hcm.personnelnumber                                     as PersonnelNumber,
    t.userdefaultwarehouse                                  as DefaultWarehouse,
    coalesce(t.disabled = 1 or t.Sys_IsDeleted, true)       as IsDisabled,       -- inferred users are no longer a user in D365
    t.userid is null                                        as IsInferred,       -- user id on work lines without a WHS user
    case when nullif(t.username, '') is not null then 'WHS username' else 'User ID' end
                                                            as NameSource,
    coalesce(lower(t.dataareaid), 'xxxxx')                    as CompanyId
from work_users t

full join work_line_users wl
    on  lower(t.userid) = wl.UserId

left join silver.d365_userinfo ui
    on  lower(trim(t.username)) = lower(trim(ui.name))
    and ui.Sys_IsActive = 1

left join silver.d365_dirpersonuser dpu
    on  lower(ui.fno_id) = lower(dpu.user)
    and dpu.Sys_IsActive = 1

left join silver.d365_dirpartytable dpt
    on  dpu.personparty = dpt.recid
    and dpt.Sys_IsActive = 1

left join silver.d365_hcmworker hcm
    on  dpu.personparty = hcm.person
    and hcm.Sys_IsActive = 1
""")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ### Load data

# CELL ********************

gold.create_table(
    table_path=GOLD_TABLE_LOCATION,
    gold_df=df_mapping,
    business_keys=business_key_columns,
    spark=spark,
    perform_schema_evolution=False
)

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }