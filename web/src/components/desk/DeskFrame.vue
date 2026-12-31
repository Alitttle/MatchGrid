<script setup lang="ts">
import {computed} from 'vue'
import {ArrowUpRight, RefreshCw} from 'lucide-vue-next'
import {board, bottleneck, busy, fmt, go, homeTitle, refreshing, role} from '../../store'
import {inProgress, overdue, tasks} from '../../workflow'
defineEmits(['refresh'])
const overdueCount=computed(()=>inProgress.value.filter(overdue).length)
</script>

<template>
<div class="role-desk" :data-desk="role">
  <header class="desk-heading">
    <div class="desk-heading-title">
      <h1 tabindex="-1" aria-describedby="task-summary">{{homeTitle}}</h1>
      <button class="bare" aria-label="刷新数据" :title="'上次更新 '+fmt(board.server_time)"
        :disabled="refreshing||busy" @click="$emit('refresh')"><RefreshCw :size="16" :class="{spin:refreshing}"/></button>
    </div>
    <div class="queue-top">
      <nav v-if="role!=='dept'" class="tabs" aria-label="工作台视图">
        <button @click="go('/tasks')">全部待办 {{tasks.length}}<ArrowUpRight :size="15"/></button>
        <button @click="bottleneck=true" title="已授权范围内所有进行中的应聘">招聘卡点 · {{overdueCount}} 项超时</button>
      </nav>
      <button v-else class="desk-scope" @click="go('/jobs',{owned:true})">我发起的全部需求<ArrowUpRight :size="15"/></button>
    </div>
    <div class="desk-action"><slot name="action"/></div>
  </header>
  <slot/>
</div>
</template>

<style src="./desk.css"></style>
