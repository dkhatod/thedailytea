export interface StudyProperty {
 id: string;
 name: string;
 type: 'text' | 'list' | 'number' | 'checkbox' | 'date' | 'datetime';
 value: string;
}
