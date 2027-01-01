<script setup lang="ts">
import { computed } from 'vue';
import { tagsLength, withoutBrackets, YOUTUBE, youtubeDescription } from '../publishing';
import CopyButton from './CopyButton.vue';
import { CheckField, FieldRow, ProblemText, TextField } from './fields';
import { useOpenProject } from './useProject';

/** The texts for YouTube, to check, change and copy. */
const { project } = useOpenProject();
const youtube = computed(() => project.publishing.youtube);
const title = computed(() => withoutBrackets(youtube.value.title));
const tags = computed(() => withoutBrackets(youtube.value.tags));
const description = computed(() => youtubeDescription(project));
const tagsUsed = computed(() => tagsLength(tags.value));
const tooLong = computed(() => description.value.length > YOUTUBE.description);
const used = (length: number, limit: number) => `${length.toLocaleString('en')} / ${limit.toLocaleString('en')}`;
</script>

<template>
  <section class="stack border-t border-line pt-3.5" aria-labelledby="youtube-title">
    <h3 id="youtube-title" class="font-semibold">YouTube</h3>
    <FieldRow v-slot="{ id }" label="Title" :value="used(title.length, YOUTUBE.title)">
      <input :id="id" v-model="youtube.title" type="text" :maxlength="YOUTUBE.title" />
    </FieldRow>
    <CopyButton label="Copy title" :text="title" />
    <FieldRow v-slot="{ id }" label="Text of the description">
      <textarea :id="id" v-model="youtube.description" rows="8" :maxlength="YOUTUBE.description" />
    </FieldRow>
    <TextField v-model="youtube.hashtags" label="Hashtags" :maxlength="500" hint="At the end of the description. YouTube shows up to three of them next to the title." />
    <CheckField v-model="youtube.lyrics" label="Add the lyrics" :disabled="!project.lyrics.text.trim()" hint="From the section Lyrics, without times and tags." />
    <CheckField v-model="youtube.rights" label="Add copyright, license and AI note" hint="From the section Copyright and AI." />
    <FieldRow v-slot="{ id }" label="Finished description" :value="used(description.length, YOUTUBE.description)">
      <textarea :id="id" :value="description" rows="10" readonly />
    </FieldRow>
    <ProblemText v-if="tooLong" text="The description is too long for YouTube. Shorten the text or leave out the lyrics." />
    <CopyButton label="Copy description" :text="description" :disabled="tooLong" />
    <FieldRow v-slot="{ id }" label="Tags" :value="used(tagsUsed, YOUTUBE.tags)" hint="Separated by commas.">
      <textarea :id="id" v-model="youtube.tags" rows="4" maxlength="1000" />
    </FieldRow>
    <ProblemText v-if="tagsUsed > YOUTUBE.tags" text="These are too many tags for YouTube. Remove some." />
    <CopyButton label="Copy tags" :text="tags" :disabled="tagsUsed > YOUTUBE.tags" />
    <p v-if="project.rights.ai !== 'none'" class="note">YouTube also asks about the use of AI when you upload the video. Music made by AI has to be disclosed there, see <a href="https://support.google.com/youtube/answer/14328491" target="_blank" rel="noreferrer">YouTube Help</a>.</p>
  </section>
</template>
