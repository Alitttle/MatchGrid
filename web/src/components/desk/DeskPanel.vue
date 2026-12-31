<script setup lang="ts">
import {ArrowUpRight} from 'lucide-vue-next'
defineProps<{heading:string, count?:number, more?:string, empty?:string}>()
defineEmits(['more'])
</script>
<template>
<section class="desk-panel" :aria-label="heading">
  <header>
    <h2>{{heading}}<small v-if="count!=null">{{count}}</small></h2>
    <button class="desk-link" v-if="more" @click="$emit('more')">{{more}}<ArrowUpRight :size="14"/></button>
  </header>
  <p class="desk-empty" v-if="empty">{{empty}}</p>
  <slot v-else/>
</section>
</template>
