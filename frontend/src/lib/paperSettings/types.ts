   
                                            
  
                                                                         
                                                                           
                                                                         
                                                                      
                                  
   
import type { DeskApi, Room } from '../settingsV5/deskChoices';
import type { LibrarySource } from '../settingsV5/types';

export type { DeskApi, LibrarySource, Room };

export interface SectionRow {
	id: string;
	name: string;
	parent: string | null;
	room: Room;
	hidden: boolean;
	position: number | null;
	                                                               
	cloth?: string | null;	                                                                                    
	isReader?: boolean;}

export const isReaderDeskId = (id: string): boolean => /^reader_[a-z0-9][a-z0-9_]*$/.test(id);

export interface SourceRow {
	id: string;
	name: string;
	alias: string | null;
	inPaper: boolean;
	                                                              
	desk: string | null;
	treatment: 'always_feature' | 'list_only' | null;
	muted: boolean;
	kinds: string[];
	tags: string[];
	health: string;
	failing: boolean;
	quiet: boolean;
	changed: boolean;
	                                                                       
	later?: { why: 'look' | 'fix' };
	   
                                                                      
                                                                        
                                                            
    
	recentTitles: string[];
	                                                                   
	url?: string | null;
}

export const essentialsOf = (s: SourceRow): boolean => s.treatment === 'always_feature';

                                                             
export const KIND_LABELS: Record<string, string> = {
	video: 'Video', newsletter: 'Newsletter', article: 'Writing', podcast: 'Podcast'
};

export function sectionFromApi(row: DeskApi): SectionRow {
	return {
		id: row.desk_id,
		name: row.name,
		parent: row.parent ?? null,
		room: row.room as Room,
		hidden: row.hidden,
		position: row.position,
		cloth: row.cloth ?? null,
		isReader: isReaderDeskId(row.desk_id)
	};
}

export function sourceFromApi(row: LibrarySource                                  ): SourceRow {
	return {
		id: row.id,
		name: row.name,
		alias: row.alias,
		inPaper: row.in_paper,
		desk: row.desk,
		treatment: row.treatment,
		muted: row.muted,
		kinds: row.kinds ?? [],
		tags: row.tags ?? [],
		health: row.health,
		failing: row.failing,
		quiet: row.quiet,
		changed: row.changed,
		recentTitles: []
	};
}
