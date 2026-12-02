#!/usr/bin/env python
# -*- coding: utf-8 -*-
#
# Copyright (C) 2020-2021 EDF SA
#
# Authors: CCN - HPC <dsp-cspit-ccn-hpc@edf.fr>
#
# This file is part of collectd-sdiag-plugin
#
# collectd-sdiag-plugin is free software: you can redistribute it
# and/or modify it under the terms of the GNU General Public License as
# published by the Free Software Foundation, either version 3 of the
# License, or (at your option) any later version.
#
# collectd-sdiag-plugin is distributed in the hope that it will be
# useful, but WITHOUT ANY WARRANTY; without even the implied warranty
# of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with collectd-sdiag-plugin.  If not, see
# <http://www.gnu.org/licenses/>.

import time

def get_stats(debug=False):

    import pyslurm
    stats = {}
    time_before = time.time()
    try:
        sdiag = pyslurm.statistics().get()
    except:
        return None
    time_after = time.time()

    # Plugin Stats
    stats["stats_get_time"] = time_after - time_before

    # Slurmctld Stats
    stats["server_thread_count"] = sdiag.get("server_thread_count")
    stats["agent_queue_size"] = sdiag.get("agent_queue_size")
    stats["dbd_agent_queue_size"] = sdiag.get("dbd_agent_queue_size")

    # Jobs Stats
    stats["jobs_submitted"] = sdiag.get("jobs_submitted")
    stats["jobs_started"] = sdiag.get("jobs_started")
    stats["jobs_completed"] = sdiag.get("jobs_completed")
    stats["jobs_canceled"] = sdiag.get("jobs_canceled")
    stats["jobs_failed"] = sdiag.get("jobs_failed")

    # Main Scheduler Stats
    stats["main_last_cycle"] = sdiag.get("schedule_cycle_last")
    stats["main_max_cycle"] = sdiag.get("schedule_cycle_max")
    stats["main_total_cycles"] = sdiag.get("schedule_cycle_counter")

    if sdiag.get("schedule_cycle_counter") > 0:
        stats["main_mean_cycle"] = \
            sdiag.get("schedule_cycle_sum") / \
            sdiag.get("schedule_cycle_counter")
        stats["main_mean_depth_cycle"] = \
            sdiag.get("schedule_cycle_depth") / \
            sdiag.get("schedule_cycle_counter")

    if (sdiag.get("req_time") - sdiag.get("req_time_start")) > 60:
        stats["main_cycles_per_minute"] = \
            sdiag.get("schedule_cycle_counter") / \
            ((sdiag.get("req_time") - sdiag.get("req_time_start")) / 60)

    stats["main_last_queue_length"] = sdiag.get("schedule_queue_len")

    # Backfilling stats
    stats["bf_total_jobs_since_slurm_start"] = \
        sdiag.get("bf_backfilled_jobs")
    stats["bf_total_jobs_since_cycle_start"] = \
        sdiag.get("bf_last_backfilled_jobs")
    stats["bf_total_cycles"] = sdiag.get("bf_cycle_counter")
    stats["bf_last_cycle"] = sdiag.get("bf_cycle_last")
    stats["bf_max_cycle"] = sdiag.get("bf_cycle_max")
    stats["bf_queue_length"] = sdiag.get("bf_queue_len")

    if sdiag.get("bf_cycle_counter") > 0:
        stats["bf_mean_cycle"] = (
            sdiag.get("bf_cycle_sum") / sdiag.get("bf_cycle_counter")
        )
        stats["bf_depth_mean"] = (
            sdiag.get("bf_depth_sum") / sdiag.get("bf_cycle_counter")
        )
        stats["bf_depth_mean_try"] = (
            sdiag.get("bf_depth_try_sum") / sdiag.get("bf_cycle_counter")
        )
        stats["bf_queue_length_mean"] = (
            sdiag.get("bf_queue_len_sum") / sdiag.get("bf_cycle_counter")
        )

    stats["bf_last_depth_cycle"] = sdiag.get("bf_last_depth")
    stats["bf_last_depth_cycle_try"] = sdiag.get("bf_last_depth_try")

    # RPC users stats
    rpc_user_stats = sdiag.get('rpc_user_stats')
    if rpc_user_stats is None:
        rpc_user_stats = {}
    for user, u_metrics in rpc_user_stats.items():
        metric_prefixes = ['rpc_user_' + user + '_']
        if user not in ['root', 'slurm']:
            metric_prefixes += ['rpc_user_users_']
        for metric_prefix in metric_prefixes:
            if metric_prefix + 'count' not in stats:
                stats[metric_prefix + 'count'] = 0
                stats[metric_prefix + 'total_time'] = 0
            stats[metric_prefix + 'count'] += u_metrics[u'count']
            stats[metric_prefix + 'total_time'] += u_metrics[u'total_time']
            stats[metric_prefix + 'ave_time'] = \
                stats[metric_prefix + 'total_time'] / \
                stats[metric_prefix + 'count']

    # RPC types stats
    rpc_type_stats = sdiag.get('rpc_type_stats')
    if rpc_type_stats is None:
        rpc_type_stats = {}
    for rpc_type, rpc_metrics in rpc_type_stats.items():
        for m_name, m_value in rpc_metrics.items():
            if m_name != 'id':
                metric = 'rpc_type_' + str(rpc_type) + '-' + m_name
                stats[metric] = m_value

    # pending RPC by type and sum global pending RPC counter
    metric_global = 'rpc_pending_global'
    rpc_queue_stats = sdiag.get('rpc_queue_stats')
    if rpc_queue_stats is None:
        rpc_queue_stats = {}
    stats[metric_global] = 0
    for rpc_type, rpc_metrics in rpc_queue_stats.items():
        stats[metric_global] += rpc_metrics[u'count']
        stats['rpc_pending_' + rpc_type] = rpc_metrics[u'count']

    return stats


def read():
    """Read callback for collectd."""

    stats = get_stats()
    if stats is None:
        collectd.warning("unable to get statistics from slurm")
    else:
        # Dispatch values to collectd
        for k, v in stats.items():
            if v is None:
                v = 0
            v_tmp = collectd.Values(plugin='sdiag_stats', type="gauge",
                                    type_instance=k)
            v_tmp.dispatch(values=[v])


def print_metrics(debug):
    """Read and print metrics when script is run on cmdline."""

    stats = get_stats(debug)
    if stats is not None:
        # Dispatch values to collectd
        for k, v in sorted(stats.items()):
            if v is None:
                v = 0
            print("sdiag_stats.%-30s -> %d" % (k, v))

# Try to register collectd callback
try:
  import collectd
  collectd.register_read(read)
except ImportError:
  pass
